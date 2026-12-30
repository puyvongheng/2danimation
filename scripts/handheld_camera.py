# Handheld Camera Preset: Subtle natural handheld camera shake + micro-roll
import math

amp_x = 12.0
amp_y = 8.0
amp_rot = 1.2
step = 3

for f in range(0, doc.total_frames, step):
    t = f * 0.35
    cx = math.sin(t * 1.3) * amp_x + math.cos(t * 2.7) * (amp_x * 0.4)
    cy = math.cos(t * 1.1) * amp_y + math.sin(t * 2.3) * (amp_y * 0.4)
    rot = math.sin(t * 0.9) * amp_rot
    state.set_frame(f)
    state.set_camera_property_keyframe("x", cx)
    state.set_camera_property_keyframe("y", cy)
    state.set_camera_property_keyframe("rotation", rot)
    state.set_camera_property_keyframe("noise_amp", 6.0)

state.set_frame(0)
print(f"Applied Handheld Camera Shake across {doc.total_frames} frames!")
