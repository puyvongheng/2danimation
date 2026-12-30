# Auto-enable Bone Dynamics on Hair / Tail / Child bones
if isinstance(selected_layer, BoneLayer):
    cnt = 0
    for b in selected_layer.bones:
        if selected_bone is None or b.parent_id == selected_bone.id or 'hair' in b.name.lower() or 'tail' in b.name.lower():
            b.dynamics_enabled = True
            b.spring_force = 2.5
            b.damping_force = 1.2
            b.gravity = 1.1
            cnt += 1
    print(f'Enabled dynamics on {cnt} bone(s)!')
else:
    print('Select a BoneLayer first.')
