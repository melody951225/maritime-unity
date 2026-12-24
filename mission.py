"""Visibility graph for horizontal routes through circular exclusions."""
import heapq
import math
import numpy as np


def plan(vehicle, goal, objects):
    start = vehicle.p[:2].copy()
    end = np.array(goal, float)
    circles = []
    points = [start, end]
    for o in objects:
        if o.kind != "obstacle":
            continue
        r = o.radius + vehicle.radius + 2
        dz = abs(o.p[2]-vehicle.p[2])
        if dz >= r:
            continue
        radius = math.sqrt(r*r-dz*dz)
        circles.append((o.p[:2], radius))
        for angle in np.arange(12)*math.pi/6:
            points.append(o.p[:2]+(radius+4)*np.array([math.cos(angle),math.sin(angle)]))

    def clear(a,b):
        delta = b-a
        for c,r in circles:
            t = max(0,min(1,(c-a)@delta/max(1e-9,delta@delta)))
            if np.linalg.norm(a+t*delta-c) < r:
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
