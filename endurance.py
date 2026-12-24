"""Accelerated regression, no real-time sleeps, exercises the normal sensor path."""
import time
import json
import numpy as np
from server import Simulation, encode

def check(seconds=600):
    np.random.seed(42)
    sim=Simulation()
    start=time.monotonic()
    count=0
    for index in range(seconds*50):
        if index and index%5000==0:
            sim.load("harbor" if sim.world=="offshore" else "offshore")
        sim.step()
        if sim.tick%5==0:
            state=json.loads(encode(sim.frame()))
            assert state["tick"]==index%5000+1
            assert len(state["entities"])==(6 if sim.world=="harbor" else 4)
            count+=1
    print(json.dumps(dict(sim_seconds=seconds,frames=count,generations=sim.generation,
                          wall_seconds=round(time.monotonic()-start,2))))

if __name__=="__main__":
    check()
