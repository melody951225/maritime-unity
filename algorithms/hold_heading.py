"""Reference plug-in that holds each vehicle's current heading and speed."""


class Algorithm:
    def reset(self, sim):
        self.targets = {obj.id: (obj.speed, obj.heading)
                        for obj in sim.entities.values() if obj.kind in {"USV", "UAV", "UUV"}}

    def step(self, sim):
        for obj in sim.entities.values():
            if obj.id in self.targets:
                obj.drive(*self.targets[obj.id])
