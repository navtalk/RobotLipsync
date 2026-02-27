import pygame
import json
import os
import math
import cv2
import numpy as np
import subprocess  # 👈 Import this library to automatically run Rhubarb
from moviepy import AudioFileClip, VideoFileClip

# ==========================================
# 🎛️ Parameter Console (NOMI Style)
# ==========================================

# 1. Enter your new audio file name here!!!
AUDIO_FILENAME = "news.wav"  # <--- Change this, e.g., "test.wav"
# 2. Auto-generated JSON name (Leave it, it will be created automatically)
JSON_FILENAME = "lipsync_data.json"  # Recommended to keep this fixed for easy reuse

# NOMI Style Parameters
EYE_RADIUS = 35
PUPIL_RADIUS = 12
EYE_DISTANCE = 110
EYE_Y_OFFSET = -60
MOUTH_WIDTH_BASE = 50
MOUTH_THICKNESS = 6
MOUTH_Y_OFFSET = 60
COLOR_THEME = (0, 255, 255)
BLACK = (0, 0, 0)
FPS = 30
OUTPUT_FILENAME = "robot_nomi_final.mp4"
RHUBARB_EXE = "rhubarb.exe"  # Make sure this executable is in the same directory

# ==========================================
# Core Logic
# ==========================================

MOUTH_SHAPES = {
    'X': (MOUTH_WIDTH_BASE, MOUTH_THICKNESS),
    'A': (MOUTH_WIDTH_BASE + 2, MOUTH_THICKNESS),
    'B': (MOUTH_WIDTH_BASE + 5, 15),
    'C': (MOUTH_WIDTH_BASE + 15, 25),
    'D': (MOUTH_WIDTH_BASE + 10, 20),
    'E': (MOUTH_WIDTH_BASE - 5, 20),
    'F': (MOUTH_WIDTH_BASE - 5, 15),
    'G': (MOUTH_WIDTH_BASE + 5, 12),
    'H': (MOUTH_WIDTH_BASE + 10, 25)
}


class Spring:
    def __init__(self, val, stiffness=0.3, damping=0.55):
        self.val = val
        self.target = val
        self.vel = 0
        self.stiffness = stiffness
        self.damping = damping

    def update(self):
        force = (self.target - self.val) * self.stiffness
        self.vel += force
        self.vel *= self.damping
        self.val += self.vel
        return self.val


def ensure_lipsync_data():
    """🔥 Core function: Auto-check and generate JSON"""
    if not os.path.exists(AUDIO_FILENAME):
        print(f"❌ Error: Audio file '{AUDIO_FILENAME}' not found")
        return False

    # If JSON doesn't exist, or audio is newer than JSON (meaning you changed the audio)
    if not os.path.exists(JSON_FILENAME) or \
            os.path.getmtime(AUDIO_FILENAME) > os.path.getmtime(JSON_FILENAME):

        print(f"⚡ New audio detected! Calling Rhubarb to auto-generate lip-sync data...")
        if not os.path.exists(RHUBARB_EXE):
            print(f"❌ Error: {RHUBARB_EXE} not found!")
            return False

        try:
            # Run command automatically
            subprocess.run([RHUBARB_EXE, "-f", "json", "-o", JSON_FILENAME, AUDIO_FILENAME], check=True)
            print("✅ Lip-sync data generated successfully!")
        except Exception as e:
            print(f"❌ Generation failed: {e}")
            return False

    return True


def draw_eye(screen, center_x, center_y, radius, pupil_r, is_blinking):
    current_radius_y = radius
    current_pupil_y = pupil_r
    if is_blinking:
        current_radius_y = 4
        current_pupil_y = 0

    # Glow effect
    glow_surf = pygame.Surface((radius * 2 + 40, radius * 2 + 40), pygame.SRCALPHA)
    pygame.draw.ellipse(glow_surf, (*COLOR_THEME, 40),
                        (20, 20 + (radius - current_radius_y), radius * 2, current_radius_y * 2))
    screen.blit(glow_surf, (center_x - radius - 20, center_y - radius - 20))

    # Eyeball
    rect_eye = pygame.Rect(center_x - radius, center_y - current_radius_y,
                           radius * 2, current_radius_y * 2)
    pygame.draw.ellipse(screen, COLOR_THEME, rect_eye)

    # Pupil
    if current_pupil_y > 0:
        rect_pupil = pygame.Rect(center_x - pupil_r, center_y - current_pupil_y,
                                 pupil_r * 2, current_pupil_y * 2)
        pygame.draw.ellipse(screen, BLACK, rect_pupil)


def draw_mouth(screen, x, y, w, h, color):
    radius = int(min(w, h) / 2)
    glow_surf = pygame.Surface((int(w) + 40, int(h) + 40), pygame.SRCALPHA)
    pygame.draw.rect(glow_surf, (*color, 30), (0, 0, w + 40, h + 40), border_radius=radius + 20)
    screen.blit(glow_surf, (x - 20, y - 20))
    pygame.draw.rect(screen, color, (x, y, w, h), border_radius=radius)


def render():
    # 1. First check the data, auto-generate if missing
    if not ensure_lipsync_data():
        return

    print("🚀 Starting video render...")
    audio_clip = AudioFileClip(AUDIO_FILENAME)
    duration = audio_clip.duration

    pygame.init()
    WIDTH, HEIGHT = 800, 600
    screen = pygame.Surface((WIDTH, HEIGHT))

    temp_video = "temp_nomi.mp4"
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    video_writer = cv2.VideoWriter(temp_video, fourcc, FPS, (WIDTH, HEIGHT))

    with open(JSON_FILENAME, "r") as f:
        cues = json.load(f)['mouthCues']

    mouth_w = Spring(MOUTH_WIDTH_BASE)
    mouth_h = Spring(MOUTH_THICKNESS)

    total_frames = int(duration * FPS)

    for frame in range(total_frames):
        current_time = frame / FPS

        target_shape = 'X'
        for cue in cues:
            if cue['start'] <= current_time <= cue['end']:
                target_shape = cue['value']
                break

        t_w, t_h = MOUTH_SHAPES.get(target_shape, (MOUTH_WIDTH_BASE, MOUTH_THICKNESS))

        jitter = 0
        breathing = math.sin(current_time * 2.5) * 1.5
        if target_shape not in ['X', 'A']:
            jitter = math.sin(current_time * 20) * 1.5

        mouth_w.target = t_w + breathing + jitter
        mouth_h.target = t_h

        curr_w = mouth_w.update()
        curr_h = mouth_h.update()

        screen.fill(BLACK)
        center_x, center_y = WIDTH // 2, HEIGHT // 2

        is_blinking = False
        if (current_time % 3.5) < 0.15:
            is_blinking = True

        draw_eye(screen, center_x - EYE_DISTANCE // 2, center_y + EYE_Y_OFFSET,
                 EYE_RADIUS, PUPIL_RADIUS, is_blinking)
        draw_eye(screen, center_x + EYE_DISTANCE // 2, center_y + EYE_Y_OFFSET,
                 EYE_RADIUS, PUPIL_RADIUS, is_blinking)

        rect_x = center_x - curr_w / 2
        rect_y = center_y + MOUTH_Y_OFFSET - curr_h / 2
        draw_mouth(screen, rect_x, rect_y, curr_w, curr_h, COLOR_THEME)

        view = pygame.surfarray.array3d(screen)
        view = cv2.cvtColor(view.transpose([1, 0, 2]), cv2.COLOR_RGB2BGR)
        video_writer.write(view)

        if frame % 30 == 0:
            print(f"Progress: {int(frame / total_frames * 100)}%", end="\r")

    video_writer.release()
    print("\n✅ Video generation complete, merging audio...")

    # =================================================
    # 👇👇👇 Core fix area: Resolve WinError 32 👇👇👇
    # =================================================
    try:
        video_clip = VideoFileClip(temp_video)

        # Compatibility for old/new MoviePy versions
        if hasattr(video_clip, 'with_audio'):
            final_video = video_clip.with_audio(audio_clip)
        else:
            final_video = video_clip.set_audio(audio_clip)

        final_video.write_videofile(OUTPUT_FILENAME, codec='libx264', audio_codec='aac')

        # 🔥 [CRITICAL] Explicitly close all resources to release file locks
        print("🔒 Releasing file resources...")
        video_clip.close()
        audio_clip.close()
        final_video.close()

        # Double-check and delete temporary files
        if os.path.exists(temp_video):
            try:
                os.remove(temp_video)
                print("🗑️ Temporary files cleaned up successfully")
            except PermissionError:
                print("⚠️ Warning: Temp file is still locked and cannot be deleted, but this won't affect the final video.")

        print(f"🎉 Perfect! Your NOMI robot video has been generated: {OUTPUT_FILENAME}")

    except Exception as e:
        print(f"⚠️ Audio merging error: {e}")
        # Try to close even if an error occurs
        try:
            if 'video_clip' in locals(): video_clip.close()
            if 'audio_clip' in locals(): audio_clip.close()
        except:
            pass


if __name__ == "__main__":
    render()