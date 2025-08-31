from typing import Optional, List

class ChatProvider:
    def chat(self, prompt: str, system: Optional[str] = None, model: Optional[str] = None) -> str:
        raise NotImplementedError

class ImageProvider:
    def text_to_image(self, prompt: str, style: Optional[str] = None) -> bytes:
        raise NotImplementedError

class VisionProvider:
    def describe_image(self, image_bytes: bytes) -> str:
        raise NotImplementedError

class VideoProvider:
    def text_to_video(self, prompt: str) -> bytes:
        raise NotImplementedError

    def images_to_video(self, images: List[bytes]) -> bytes:
        raise NotImplementedError