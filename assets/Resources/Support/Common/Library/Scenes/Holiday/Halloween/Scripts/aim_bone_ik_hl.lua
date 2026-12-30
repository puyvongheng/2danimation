function LayerScript(moho)


-- version 0.91    ...to match the FKIK_manipualate tool  0.91
-- this is a rewrite by capricorn33 of heyvern's original aim bone script. The goal is to use
-- the IK ANGLE SOLVE function instead of vern's algorithm. We want the parent bones of
-- the aimbone to move too, not only the aimbone.

-- note:  no kind of SCALING is not implemented yet.  I left heyvern's code with scalebone and scaletoggle
-- untouched though, might find a use for it still...


    local layer = moho.layer
    if ( not layer:IsBoneType() ) then
        return
    end
    local skel = moho:Skeleton()
    local boneCount = skel:CountBones()
    if ( boneCount == 0) then
        return
    end

        layer.aimGrps = {} -- list of bone pairs for "pointing"
        layer.tester = nil
        for b = 0, boneCount - 1 do
            local bone = skel:Bone(b)
            local boneName = skel:Bone(b):Name()
            if (layer.tester ~= nil) then
                if (layer.tester == boneName) then
                    boneName = b .. boneName
                end
                if (layer.tester ~= boneName) then
                    layer.tester = skel:Bone(b):Name()
                end
            else
                layer.tester = skel:Bone(b):Name()
            end

            local Baimer = string.find(boneName, '.aim') -- bone that points to the target
            local Btarget = string.find(boneName, '.trg') -- target of the pointer bone
            local ScaleToggle = string.find(boneName, '.sct') -- turn scaling on and off by rotating this bone

            if ( Baimer or Btarget or ScaleToggle ) then
                local name = string.sub(boneName, 1, -5)
                if (layer.aimGrps[name] == nil) then
                    layer.aimGrps[name] = {}
                    layer.aimGrps[name].name = name
                    layer.aimGrps[name].bid = skel:BoneID(bone)
                end
                if (Baimer) then
                    layer.aimGrps[name].Bp = bone
                end
                if (Btarget) then
                    layer.aimGrps[name].Bt = bone
                end
                if (ScaleToggle) then
                    layer.aimGrps[name].st = bone
                end
            end
        end

    if (moho.frame > 0) then
        if (layer.aimGrps ~= nil) then
            for name, line in pairsByKeys(layer.aimGrps) do
                local aimer = layer.aimGrps[name].Bp
                local target = layer.aimGrps[name].Bt
                local toggle = nil     -- toggle for scale off/on    0=off

--DEV errorcatching pairs
				if (target == nil) or (aimer == nil) then
					print  "error, aim / trg pairs mismatching"
					break
				end
--ENDDEV ************


                if (layer.aimGrps[name].st) then    -- check if scalebone activated
                    toggle = layer.aimGrps[name].st.fAngle
                end

                local inverseAIM = LM.Matrix:new_local()

                local offset = LM.Vector2:new_local()     -- offset(vec2)  offset translate vector from target bone
                offset.x = target.fPos.x
                offset.y = target.fPos.y

                local TRGBoneP = skel:Bone(target.fParent)   -- has targetbone got any parents?
                if ( TRGBoneP ~= nil) then
                    TRGBoneP.fMovedMatrix:Transform(offset)
                end

				-- putting in the IK RESOLVE code instead of heyvern's solution ===========================================

			-- Get boneID for .aim and .trg bones.     Saved ID:s in 'BaimerID' and 'BtargetID'
				local BaimerID = skel:BoneID(aimer)
 				local BtargetID = skel:BoneID(target)
				local boneVec = LM.Vector2:new_local()

				boneVec = boneVec + offset + skel:Bone(BtargetID).fOffset

				skel:IKAngleSolver(BaimerID, boneVec, 2)          -- testing itermuliplier values. standard is 1
				local AimBone = skel:Bone(BaimerID)

				if (not testMode) then
					while AimBone.fParent >= 0 do
						if (skel.CountBoneChildren(skel, AimBone.fParent, true) > 1) then
							break
						end
						AimBone = skel:Bone(AimBone.fParent)
					end
				end

				moho:Skeleton():UpdateBoneMatrix()
            end
        end

    end
end
function pairsByKeys (t, f)
    local a = {}
        for n in pairs(t) do table.insert(a, n) end
            table.sort(a, f)
            local i = 0      -- iterator variable
            local iter = function ()   -- iterator function
            i = i + 1
            if a[i] == nil then return nil
            else return a[i], t[a[i]]
            end
        end
    return iter
end
