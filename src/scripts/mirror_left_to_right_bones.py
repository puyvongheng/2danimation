# Mirror L_ bone angles to R_ bones at current frame
if isinstance(selected_layer, BoneLayer):
    by_name = {b.name: b for b in selected_layer.bones}
    cnt = 0
    for b in selected_layer.bones:
        if b.name.startswith('L_') and ('R_' + b.name[2:]) in by_name:
            rb = by_name['R_' + b.name[2:]]
            tr_l = selected_layer.bone_tracks.get(f'{b.id}:angle')
            val = tr_l.keyframes[-1].value if (tr_l and tr_l.keyframes) else b.angle
            state.set_bone_angle(selected_layer, rb.id, -val)
            cnt += 1
    print(f'Mirrored {cnt} L_->R_ bone(s) at frame {frame}.')
else:
    print('Select a BoneLayer first.')
