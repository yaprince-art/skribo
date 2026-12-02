
class Scene:

    def __init__(
        self,
        title,
        image,
        style="whiteboard",
        duration=5,
        transition="fade"
    ):

        self.title = title
        self.image = image
        self.style = style
        self.duration = duration
        self.transition = transition


class Timeline:

    def __init__(self):

        self.scenes = []

    def add_scene(self, scene):

        self.scenes.append(scene)

    def remove_scene(self, index):

        if 0 <= index < len(self.scenes):
            self.scenes.pop(index)

    def total_duration(self):

        return sum(scene.duration for scene in self.scenes)