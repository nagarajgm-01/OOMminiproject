import os
import cv2
import numpy as np
from PIL import Image


def validate_image(file_path):
    if not os.path.isfile(file_path):
        return False, "Image file was not found."
    try:
        with Image.open(file_path) as image:
            image.verify()
        return True, "Valid image"
    except Exception:
        return False, "The selected file cannot be processed as an image."


def resize_image(image, max_width=2000):
    if image is None:
        return image
    height, width = image.shape[:2]
    if width > max_width:
        scale = max_width / float(width)
        image = cv2.resize(image, (max_width, int(height * scale)), interpolation=cv2.INTER_AREA)
    return image


def convert_to_grayscale(image):
    if len(image.shape) == 2:
        return image
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def improve_contrast(image):
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(image)


def remove_noise(image):
    return cv2.fastNlMeansDenoising(image, None, 10, 7, 21)


def preprocess_image(file_path):
    image = cv2.imread(file_path)
    if image is None:
        raise ValueError("The image cannot be processed.")
    image = resize_image(image)
    image = convert_to_grayscale(image)
    image = improve_contrast(image)
    image = remove_noise(image)
    _, threshold = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return threshold
