# Orbit Camera Preset: Smooth 3D pan/yaw orbit around the stage center
step = max(2, doc.total_frames // 24)
for f in range(0, doc.total_frames, step):
    t = f / max(1.0, float(doc.total_frames - 1))
    yaw = -45.0 + 90.0 * t
    state.set_frame(f)
    state.set_camera_property_keyframe("yaw_y", yaw)

state.set_frame(doc.total_frames - 1)
state.set_camera_property_keyframe("yaw_y", 45.0)
state.set_frame(0)
print(f"Applied Orbit Camera (-45° -> +45° yaw) across {doc.total_frames} frames!")
