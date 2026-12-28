import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import pygame

# SETTINGS
BASE = Path(__file__).parent
VIDEO_PATH = BASE / "eye.mp4"
SONG_PATH = BASE / "song.mp3"
OUTPUT_PATH = BASE / "output.mp4"
COLS = 140
FONT_SIZE = 10
COLOUR_MODE = True
ASCII_CHARS = " .:-=+*#%@"

SAVE = "--save" in sys.argv  # python eye.py --save

pygame.font.init()

font = pygame.font.SysFont("menlo,consolas,dejavusansmono,couriernew",
                           FONT_SIZE, bold=True)
CELL_W = font.size("A")[0]
CELL_H = font.get_linesize()

cap = cv2.VideoCapture(str(VIDEO_PATH))
if not cap.isOpened():
    sys.exit("Cannot open eye.mp4")
if not SONG_PATH.is_file():
    sys.exit("Cannot find song.mp3")

fps = cap.get(cv2.CAP_PROP_FPS)
if fps <= 0:
    fps = 25

ret, frame = cap.read()
if not ret:
    sys.exit("No video frames found")

# Crop black borders using first visible frame
gray_first = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
coords = cv2.findNonZero(
    cv2.threshold(gray_first, 20, 255, cv2.THRESH_BINARY)[1]
)

if coords is not None:
    x, y, w, h = cv2.boundingRect(coords)
    pad = 10
    x1 = max(0, x - pad)
    y1 = max(0, y - pad)
    x2 = min(frame.shape[1], x + w + pad)
    y2 = min(frame.shape[0], y + h + pad)
else:
    x1, y1 = 0, 0
    x2, y2 = frame.shape[1], frame.shape[0]

h, w = frame[y1:y2, x1:x2].shape[:2]
ROWS = max(1, int(COLS * h / w * CELL_W / CELL_H))
WIDTH = COLS * CELL_W
HEIGHT = ROWS * CELL_H
num_chars = len(ASCII_CHARS) - 1
cache = {}


def draw(surface, frame):
    rgb = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2RGB)
    small = cv2.resize(rgb, (COLS, ROWS), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    surface.fill((0, 0, 0))

    for row in range(ROWS):
        for col in range(COLS):
            char = ASCII_CHARS[int(gray[row, col] / 255 * num_chars)]
            if char == " ":
                continue

            if COLOUR_MODE:
                color = tuple(int(v) for v in small[row, col])
            else:
                color = (220, 220, 220)

            key = (char, color)
            if key not in cache:
                cache[key] = font.render(char, True, color)
            surface.blit(cache[key], (col * CELL_W, row * CELL_H))


def next_frame():
    """Read the next frame, restarting the video when it ends."""
    ok, image = cap.read()
    if not ok:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, image = cap.read()
    if not ok:
        sys.exit("Cannot read eye.mp4")
    return image


def save_video():
    """Render the whole song to output.mp4."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("Install FFmpeg first")
    length = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(SONG_PATH)], text=True))

    encoder = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}",
         "-r", str(fps), "-i", "-", "-i", str(SONG_PATH),
         "-map", "0:v", "-map", "1:a",
         "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
         "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", str(OUTPUT_PATH)],
        stdin=subprocess.PIPE)

    surface = pygame.Surface((WIDTH, HEIGHT))
    image = frame
    total = int(length * fps)
    for number in range(total):
        draw(surface, image)
        encoder.stdin.write(pygame.image.tostring(surface, "RGB"))
        image = next_frame()
        if number % 30 == 0:
            print(f"\rSaving {number * 100 // total}%", end="", flush=True)

    encoder.stdin.close()
    if encoder.wait() != 0:
        sys.exit("\nFFmpeg failed")
    print(f"\rSaved: {OUTPUT_PATH}")


def play():
    """Show the animation in a window with the song."""
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("ASCII EYES - COLOUR EDITION")
    clock = pygame.time.Clock()
    pygame.mixer.music.load(str(SONG_PATH))
    pygame.mixer.music.play(-1)

    image = frame
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

        draw(screen, image)
        pygame.display.flip()
        clock.tick(fps)
        image = next_frame()

    pygame.quit()


if SAVE:
    save_video()
else:
    play()

cap.release()
