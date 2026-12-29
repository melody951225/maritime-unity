"""NED proxies. Upright boxes and finite cylinders follow heading, not roll/pitch."""
import math
import numpy as np


def rotation(att):
    r, p, y = att
    a, b, c = math.cos(r), math.cos(p), math.cos(y)
    u, v, w = math.sin(r), math.sin(p), math.sin(y)
    return np.array([[b*c, u*v*c-a*w, a*v*c+u*w],
                     [b*w, u*v*w+a*c, a*v*w-u*c], [-v, u*b, a*b]])


class Shape:
    def __init__(self, spec):
        self.spec = spec
        self.type = spec["type"]
        self.sphere = self.type == "sphere"
        self.box = self.type == "box"
        self.r = spec.get("radius", 0)
        self.h = spec.get("height", self.r*2)/2
        self.half = np.array([spec.get("length", 0)/2, spec.get("width", 0)/2])
        self.radius = float(np.linalg.norm(self.half)) if self.box else self.r
        self.bound = self.r if self.sphere else math.hypot(self.radius,self.h)
        self.offset = np.array(spec["offset"])
        self.update(np.zeros(3),0.)

    def update(self, pos, yaw):
        c,s = math.cos(yaw), math.sin(yaw)
        self.axes = np.array([[c,s],[-s,c]])
        self.center = pos + self.offset
        self.center[:2] = pos[:2] + self.offset[:2] @ self.axes

    def nearest(self, p):
        d = p - self.center
        if self.sphere:
            return self.center + d * min(1., self.r/max(1e-10,np.linalg.norm(d)))
        if self.box:
            d[:2] = np.clip(self.axes @ d[:2], -self.half, self.half) @ self.axes
        else:
            d[:2] *= min(1., self.r/max(1e-10,np.linalg.norm(d[:2])))
        d[2] = np.clip(d[2],-self.h,self.h)
        return self.center+d

    def rays(self, origin, directions):
        """Distances to first surface for N unit rays, inf for misses."""
        a = origin - self.center
        v = directions
        def slab(x, speed, half):
            flat = np.abs(speed)<1e-10
            divisor = np.where(flat,1.,speed)
            t1,t2 = (-half-x)/divisor,(half-x)/divisor
            return (np.where(flat, np.where(abs(x)<=half,-np.inf,np.inf),np.minimum(t1,t2)),
                    np.where(flat, np.inf,np.maximum(t1,t2)))
        if self.box:
            lo,hi = slab(self.axes @ a[:2],v[:,:2] @ self.axes.T,self.half)
            enter,leave = lo.max(axis=1),hi.min(axis=1)
        else:
            n = 3 if self.sphere else 2
            b = v[:,:n] @ a[:n]
            q = np.sum(v[:,:n]**2,axis=1)
            c = a[:n]@a[:n]-self.r**2
            disc = b*b-q*c
            root = np.sqrt(np.maximum(0.,disc))
            denom = np.maximum(q,1e-16)
            enter,leave = (-b-root)/denom,(-b+root)/denom
            enter = np.where((disc < -1e-9)|((q<1e-16)&(c>0)),np.inf,enter)
            leave = np.where(q<1e-16,np.inf,leave)
        if not self.sphere:
            low,high = slab(a[2],v[:,2],self.h)
            enter,leave = np.maximum(enter,low),np.minimum(leave,high)
        return np.where(leave>=np.maximum(0.,enter),np.maximum(0.,enter),np.inf)

    def gap(self, other, delta):
        """Separating distance or a lower bound, nonpositive for overlap."""
        if self.box and other.box:
            axes = np.vstack((self.axes,other.axes))
            extent = abs(axes @ self.axes.T) @ self.half + abs(axes @ other.axes.T) @ other.half
            return max(abs(delta[2])-self.h-other.h, np.max(abs(axes @ delta[:2])-extent))
        if other.box:
            return other.gap(self,-delta)
        if self.sphere and not other.sphere:
            return other.gap(self,-delta)
        if self.sphere:
            return np.linalg.norm(delta)-self.r-other.r
        if self.box:
            side = np.linalg.norm(np.maximum(0,abs(self.axes @ delta[:2])-self.half))
        else:
            side = np.linalg.norm(delta[:2])-self.r
        dz = abs(delta[2])-self.h
        if other.sphere:
            return math.hypot(max(0,side),max(0,dz))-other.r
        return max(side-other.r,dz-other.h)

    def swept(self, other, start):
        end = self.center-other.center
        motion = end-start
        speed = math.sqrt(motion @ motion)
        if start @ start > (self.bound+other.bound+speed)**2:
            return False
        t = 0.
        for _ in range(64):
            gap = self.gap(other,start+motion*t)
            if gap <= 1e-7:
                return not (t==0 and self.gap(other,end)>gap+1e-7)
            if gap > speed*(1-t) or speed<1e-12:
                return False
            t += gap/speed
        return True


def visible(obj, device):
    c = obj.shape
    if not obj.perception[("sonar" if device=="sidescan" else device)+"_visible"]:
        return False
    if device in ("sonar","sidescan"):
        return c.center[2]+c.h>=0
    if device=="radar":
        return c.center[2]-c.h<=0
    return True


def echoes(origin, axes, objects, device):
    """Aim at closest surface, discard returns blocked by another visible proxy."""
    if not objects:
        return [], []
    delta=np.array([o.shape.nearest(origin)-origin for o in objects])
    length=np.linalg.norm(delta,axis=1)
    rays=delta/np.maximum(length[:,None],1e-9)
    keep=length>1e-6
    for i,obj in enumerate(objects):
        blocked=obj.shape.rays(origin,rays)<length-1e-6
        blocked[i]=False
        keep &= ~blocked
    return list(delta[keep]@axes), [objects[i] for i in np.flatnonzero(keep)]


class Lidar:
    def __init__(self, mount):
        self.horizontal_fov = math.radians(mount["fov"])
        self.limit = mount["range"]
        self.angles = np.linspace(-self.horizontal_fov/2,self.horizontal_fov/2,
                                  mount["beams"],endpoint=False)
        self.dirs = np.column_stack((np.cos(self.angles),np.sin(self.angles),
                                     np.zeros_like(self.angles)))

    def scan(self, origin, axes, targets):
        dirs = self.dirs @ axes.T
        if not targets:
            return []
        distances = np.stack([o.shape.rays(origin,dirs) for o in targets])
        ids = distances.argmin(axis=0)
        hits = []
        for i,index in enumerate(ids):
            d = float(distances[index,i])
            if .01<=d<=self.limit:
                target = targets[index]
                a = float(self.angles[i])
                hits.append(dict(target=target.id, beam=i, range=d,true_range=d,
                                 azimuth=a,true_azimuth=a,material=target.perception["material"],
                                 point_ned=(origin+dirs[i]*d).tolist()))
        return hits
