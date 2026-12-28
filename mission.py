"""Visibility graph for horizontal routes through inflated horizontal sections of NED collision proxies."""
import heapq
import math
import numpy as np


def plan(vehicle, goal, objects):
    start = vehicle.p[:2].copy()
    end = np.array(goal, float)
    shapes = []
    points = [start, end]
    margin = vehicle.radius + np.linalg.norm(vehicle.shape.offset[:2]) + 2
    for o in objects:
        if o.kind != "obstacle":
            continue
        shape = o.shape
        dz = abs(shape.center[2]-vehicle.p[2]-vehicle.shape.offset[2])
        if dz > shape.h + vehicle.shape.h + 2:
            continue
        c = shape.center[:2]
        shapes.append(shape)
        if shape.box:
            for x in (-1,1):
                for y in (-1,1):
                    points.append(c+([x,y]*(shape.half+margin+3)) @ shape.axes)
        else:
            radius = shape.r + margin
            for angle in np.arange(12)*math.pi/6:
                points.append(c+(radius*1.04+4)*np.array([math.cos(angle),math.sin(angle)]))

    def clear(a,b):
        delta = b-a
        for shape in shapes:
            c = shape.center[:2]
            if shape.box:
                # Segment vs expanded oriented rectangle.
                low,high = 0.,1.
                for x,v,h in zip(shape.axes@(a-c),shape.axes@delta,shape.half+margin):
                    if abs(v)<1e-9:
                        if abs(x)>h:
                            break
                        continue
                    near,far = sorted(((-h-x)/v,(h-x)/v))
                    low,high = max(low,near),min(high,far)
                    if low>high:
                        break
                else:
                    return False
            else:
                t = max(0,min(1,(c-a)@delta/max(1e-9,delta@delta)))
                if np.linalg.norm(a+t*delta-c) < shape.r+margin:
                    return False
        return True

    queue = [(0., 0, [])]
    visited = set()
    while queue:
        cost, i, path = heapq.heappop(queue)
        if i in visited:
            continue
        visited.add(i)
        if i == 1:
            return [points[k].tolist() for k in path]
        for j,b in enumerate(points):
            if j not in visited and clear(points[i],b):
                heapq.heappush(queue,(cost+float(np.linalg.norm(points[i]-b)),j,path+[j]))
    raise ValueError("goal unreachable")


def guide(obj):
    if not obj.route:
        return
    offset = obj.route[0]-obj.p[:2]
    distance = float(np.linalg.norm(offset))
    if distance < 2:
        obj.route.pop(0)
        obj.speed = 0
        if not obj.route:
            obj.progress = "arrived"
        return
    yaw = math.atan2(offset[1],offset[0])
    obj.heading = math.degrees(yaw)%360
    obj.speed = min(2,distance*.45)*max(0,math.cos(yaw-obj.att[2]))**4
