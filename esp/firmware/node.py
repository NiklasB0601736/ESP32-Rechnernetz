"""Runtime model for one physical ESP32 node."""

class EspNode:
    """One ESP32 and the application currently running on it."""

    def __init__(self, node_id, application):
        self.node_id = node_id
        self.application = application

    def run(self):
        """Start this node's selected application."""
        print("Starting ESP32 node:", self.node_id)
        self.application.run()
