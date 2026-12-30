# Bone Audio Wiggle: Animate selected bone angle from audio waveform peaks
if not isinstance(selected_layer, BoneLayer) or selected_bone is None:
    print("Select a BoneLayer and a target Bone (e.g. Jaw/Speaker) first.")
elif not doc.audio_tracks:
    print("Import a WAV audio track first (File > Import WAV Audio).")
else:
    peaks = doc.audio_tracks[0].waveform_peaks
    if not peaks:
        print("Audio track has no waveform peaks.")
    else:
        base_ang = selected_bone.angle
        step = 2
        count = 0
        for f in range(0, min(doc.total_frames, len(peaks)), step):
            amp = float(peaks[f])
            state.set_frame(f)
            state.set_bone_angle(selected_layer, selected_bone.id, base_ang + amp * 28.0)
            count += 1
        state.set_frame(0)
        print(f"Applied Audio Wiggle ({count} keyframes) to bone '{selected_bone.name}'!")
