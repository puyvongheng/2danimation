-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_SketchBones"

-- **************************************************
-- General information about this script
-- **************************************************

LM_SketchBones = {}

LM_SketchBones.BASE_STR = 2150

function LM_SketchBones:Name()
	return "Sketch Bones"
end

function LM_SketchBones:Version()
	return "11.2"
end

function LM_SketchBones:IsBeginnerScript()
	return false
end

function LM_SketchBones:Description()
	return MOHO.Localize("/Scripts/Tool/SketchBones/Description=Draw a curve to create or reshape a chain of bones (hold <alt> to select a bone)")
end

function LM_SketchBones:Creator()
	return "Lost Marble LLC"
end

function LM_SketchBones:UILabel()
	return(MOHO.Localize("/Scripts/Tool/SketchBones/SketchBones=Sketch Bones"))
end

function LM_SketchBones:LoadPrefs(prefs)
	self.newBoneLength = prefs:GetFloat("LM_SketchBones.newBoneLength", 0.1)
	self.allowBoneScaling = prefs:GetBool("LM_SketchBones.allowBoneScaling", false)
end

function LM_SketchBones:SavePrefs(prefs)
	prefs:SetFloat("LM_SketchBones.newBoneLength", self.newBoneLength)
	prefs:SetBool("LM_SketchBones.allowBoneScaling", self.allowBoneScaling)
end

function LM_SketchBones:ResetPrefs()
	self.newBoneLength = 0.1
	self.allowBoneScaling = false
end

function LM_SketchBones:NonDragMouseMove()
	return true -- Call MouseMoved() even if the mouse button is not down
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_SketchBones.dragging = false
LM_SketchBones.selecting = false
LM_SketchBones.boneChainLength = 0
LM_SketchBones.boneChainLengthForDrawing = 0
LM_SketchBones.createMode = false
LM_SketchBones.pickedBone = -1
LM_SketchBones.hoverBone = -1
LM_SketchBones.sketchLength = 0
LM_SketchBones.newBoneLength = 0.1
LM_SketchBones.allowBoneScaling = false
LM_SketchBones.constrainSketch = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_SketchBones:IsEnabled(moho)
	if (moho:CountBones() < 1 and moho.frame > 0) then
		return false
	end
	if (moho.frame == 0 and moho:CountSelectedBones() > 1) then
		return false -- undefined in this case which bone should be the parent
	end
	return true
end

function LM_SketchBones:IsRelevant(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return false
	end
	return true
end

function LM_SketchBones:IsBonePickable(moho, skel, boneID, forDrawing)
	local bone = skel:Bone(boneID)
	local childCount = skel:CountBoneChildren(boneID, true)
	if (bone.fHidden or
		not bone:IsGroupVisible() or
		bone.fFixedAngle or
		childCount > 1 or
		bone.fAngleControlParent >= 0 or
		bone:AreDynamicsActive() or
		bone.fIgnoredByIK or
		skel:IsBoneATarget(boneID, moho.layerFrame)) then
		return false
	end
	if (bone.fParent < 0 and childCount < 1) then
		return false
	end
	if (self.pickedBone >= 0 and (not forDrawing)) then
		if (not skel:IsBoneIKChild(self.pickedBone, boneID)) then
			return false
		end
	end
	return true
end

function LM_SketchBones:PickBone(moho, mouseEvent)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return -1
	end

	local markerR = 6
	local v = LM.Vector2:new_local()
	local pt = LM.Point:new_local()
	local m = LM.Matrix:new_local()

	moho.layer:GetFullTransform(moho.frame, m, moho.document)

	for i = 0, skel:CountBones() - 1 do
		if (self:IsBonePickable(moho, skel, i, false)) then
			local bone = skel:Bone(i)
			v:Set(0, 0)
			if (moho.frame == 0) then
				bone.fRestMatrix:Transform(v)
			else
				bone.fMovedMatrix:Transform(v)
			end
			m:Transform(v)
			mouseEvent.view:Graphics():WorldToScreen(v, pt)
			if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
				return i
			end
		end
	end
	return -1
end

function LM_SketchBones:FindStrokePointAtLength(l)
	local v
	local strokeLength = 0
	for i = 1, #self.sketchPts - 1 do
		v = self.sketchPts[i + 1] - self.sketchPts[i]
		local segmentLength = v:Mag()
		if (strokeLength + segmentLength > l) then -- the desired point is in this segment
			local percent = (l - strokeLength) / segmentLength
			return self.sketchPts[i + 1] * percent + self.sketchPts[i] * (1.0 - percent)
		end
		strokeLength = strokeLength + segmentLength
	end
	-- if we get here, then the curve is too short, so pick a point straight off the end
	local prevPt = #self.sketchPts - #self.sketchPts / 4
	prevPt = LM.Round(prevPt)
	if (prevPt < 1 or prevPt == #self.sketchPts) then
		prevPt = 1
	end
	v = self.sketchPts[#self.sketchPts] - self.sketchPts[prevPt]
	if (v:Mag() < 0.000001) then
		v = self.sketchPts[#self.sketchPts] - self.sketchPts[1]
	end
	v:NormMe()
	return self.sketchPts[#self.sketchPts] + v * 100.0
end

function LM_SketchBones:SaveTempAngles(moho, skel)
	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)
		if (bone.fAnimAngle:HasKey(moho.layerFrame)) then
			bone.fTempAngle = bone.fAnimAngle:GetValue(moho.layerFrame)
		else
			bone.fTempAngle = bone.fAngle
		end
	end
end

function LM_SketchBones:RestoreTempAngles(moho, skel)
	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)
		bone.fAngle = bone.fTempAngle
		if (bone.fAnimAngle:HasKey(moho.layerFrame)) then
			bone.fAnimAngle:SetValue(moho.layerFrame, bone.fTempAngle)
		end
	end
	skel:UpdateBoneMatrix()
end

function LM_SketchBones:PickedChainLength(moho, skel, ignoreScaling)
	local v = LM.Vector2:new_local()
	local basePt = LM.Vector2:new_local()
	local tipPt = LM.Vector2:new_local()
	local bone = skel:Bone(self.pickedBone)
	local curLength = 0
	while (bone ~= nil) do
		basePt:Set(0, 0)
		if (moho.frame == 0) then
			bone.fRestMatrix:Transform(basePt)
		else
			bone.fMovedMatrix:Transform(basePt)
		end
		local childBoneID = skel:GetFirstChildBone(skel:BoneID(bone))
		local childBone = skel:Bone(childBoneID)
		if (ignoreScaling) then
			curLength = curLength + bone.fLength
		else
			if (childBone == nil) then
				tipPt:Set(bone.fLength, 0)
				if (moho.frame == 0) then
					bone.fRestMatrix:Transform(tipPt)
				else
					bone.fMovedMatrix:Transform(tipPt)
				end
			else
				tipPt:Set(0, 0)
				if (moho.frame == 0) then
					childBone.fRestMatrix:Transform(tipPt)
				else
					childBone.fMovedMatrix:Transform(tipPt)
				end
			end
			v = tipPt - basePt
			curLength = curLength + v:Mag()
		end

		if (childBoneID >= 0 and not self:IsBonePickable(moho, skel, childBoneID, false)) then
			break
		end

		bone = childBone
	end

	return curLength
end

function LM_SketchBones:CreateBonesOnPath(moho, skel)
	if (#self.sketchPts < 2) then
		return
	end

	local firstBone = true;
	local bonesLength = 0

	local parentID = -1
	for i = skel:CountBones() - 1, 0, -1 do
		local bone = skel:Bone(i)
		if (bone.fSelected) then
			parentID = i
			bone.fSelected = false
			break
		end
	end

	while (bonesLength + self.newBoneLength < self.sketchLength) do
		local bone = skel:AddBone(moho.layerFrame)
		bone.fParent = parentID
		bone.fStrength = self.newBoneLength * 2.0
		if (bone.fStrength > 1.0) then
			bone.fStrength = 1.0
		end
		bone.fAnimParent:SetValue(0, parentID)
		bone.fLength = self.newBoneLength

		if (firstBone) then
			local basePt = self:FindStrokePointAtLength(bonesLength)
			if (parentID >= 0) then
				-- transform the bone's base point into parent's coordinate system
				local inverseM = LM.Matrix:new_local()
				if (moho.frame == 0) then
					inverseM:Set(skel:Bone(parentID).fRestMatrix)
				else
					inverseM:Set(skel:Bone(parentID).fMovedMatrix)
				end
				inverseM:Invert()
				inverseM:Transform(basePt)
			end
			bone.fAnimPos:SetValue(moho.layerFrame, basePt)
		else
			local pos = LM.Vector2:new_local()
			pos:Set(self.newBoneLength, 0.0)
			bone.fAnimPos:SetValue(moho.layerFrame, pos)
		end

		local basePt = self:FindStrokePointAtLength(bonesLength)
		local tipPt = self:FindStrokePointAtLength(bonesLength + self.newBoneLength)
		if (parentID >= 0) then
			-- transform the bone's base point into parent's coordinate system
			local parentBone = skel:Bone(parentID)
			local inverseM = LM.Matrix:new_local()
			if (moho.frame == 0) then
				inverseM:Set(parentBone.fRestMatrix)
			else
				inverseM:Set(parentBone.fMovedMatrix)
			end
			inverseM:Invert()
			inverseM:Transform(basePt)
			inverseM:Transform(tipPt)
			parentBone.fSelected = false
		end

		local v = tipPt - basePt
		bone.fAngle = math.atan(v.y, v.x)

		bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
		bone.fPos:Set(bone.fAnimPos:GetValue(moho.layerFrame))
		bone.fTempPos:Set(bone.fPos)
		bone.fTempLength = bone.fLength
		bone.fTempAngle = bone.fAngle
		bone.fSelected = true

		bonesLength = bonesLength + self.newBoneLength
		firstBone = false
		parentID = skel:BoneID(bone)
		skel:UpdateBoneMatrix(parentID)
	end
end

function LM_SketchBones:AlignBonesWithPath(moho, skel)
	local v = LM.Vector2:new_local()
	local v2 = LM.Vector2:new_local()
	local basePt = LM.Vector2:new_local()
	local tipPt = LM.Vector2:new_local()
	local bone = skel:Bone(self.pickedBone)
	local curLength = 0
	local scaling = 1
	if (self.allowBoneScaling) then
		scaling = self.sketchLength / self.boneChainLength
	end
	while (bone ~= nil) do
		if (self.allowBoneScaling) then
			bone.fScale = bone.fScale * scaling
			bone.fTempScale = bone.fScale
			bone.fAnimScale:SetValue(moho.layerFrame, bone.fScale)
			skel:UpdateBoneMatrix()
		end
		basePt:Set(0, 0)
		if (moho.frame == 0) then
			bone.fRestMatrix:Transform(basePt)
		else
			bone.fMovedMatrix:Transform(basePt)
		end
		local childBoneID = skel:GetFirstChildBone(skel:BoneID(bone))
		local childBone = skel:Bone(childBoneID)
		if (childBone == nil) then
			tipPt:Set(bone.fLength, 0)
			if (moho.frame == 0) then
				bone.fRestMatrix:Transform(tipPt)
			else
				bone.fMovedMatrix:Transform(tipPt)
			end
		else
			tipPt:Set(0, 0)
			if (moho.frame == 0) then
				childBone.fRestMatrix:Transform(tipPt)
			else
				childBone.fMovedMatrix:Transform(tipPt)
			end
		end
		v = tipPt - basePt
		curLength = curLength + v:Mag()
		v2 = self:FindStrokePointAtLength(curLength) - basePt

		-- rotate the bone to line the tip up with the stroke
		v:NormMe()
		v2:NormMe()
		local angle = v:Dot(v2)
		if (angle > 1.0) then
			angle = 0
		elseif (angle < -1.0) then
			angle = math.pi
		else
			angle = math.acos(angle)
		end
		local norm = v:Cross(v2)
		if (norm.z < 0.0) then
			angle = -angle
		end
		bone.fSelected = true
		bone.fAngle = bone.fAngle + angle
		bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
		if (bone.fConstraints and (not bone.fFixedAngle)) then
			local min = bone.fAnimAngle:GetValue(moho.layerFrame)
			local max = min + bone.fMaxConstraint
			min = min + bone.fMinConstraint
			bone.fAngle = LM.Clamp(bone.fAngle, min, max)
			bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
		end
		moho.layer:UpdateCurFrame()

		if (childBoneID >= 0 and not self:IsBonePickable(moho, skel, childBoneID, false)) then
			break
		end

		bone = childBone
	end
end

function LM_SketchBones:OnMouseDown(moho, mouseEvent)
	self.hoverBone = -1
	if (moho.frame == 0 and mouseEvent.altKey) then
		self.selecting = true
		LM_SelectBone:Select(moho, mouseEvent.pt, mouseEvent.vec, mouseEvent.view, false, false)
		return
	end
	self.selecting = false

	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	if (moho.frame == 0) then
		self.createMode = true
	else
		self.createMode = false
	end

	self.dragging = true
	self.boneChainLength = 0
	self.boneChainLengthForDrawing = 0

	self.constrainSketch = mouseEvent.shiftKey

	if (self.createMode) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()
	else
		self.pickedBone = self:PickBone(moho, mouseEvent)
		if (self.pickedBone >= 0) then
			moho.document:PrepUndo(moho.layer, true)
			moho.document:SetDirty()
			skel:SelectNone()
			self:SaveTempAngles(moho, skel)
			self.boneChainLength = self:PickedChainLength(moho, skel, false)
			if (self.allowBoneScaling) then
				self.boneChainLengthForDrawing = self:PickedChainLength(moho, skel, true)
			else
				self.boneChainLengthForDrawing = self.boneChainLength
			end
		end
	end

	self.sketchPts = {}
	self.sketchLength = 0
	local v = LM.Vector2:new_local()
	v:Set(mouseEvent.vec)
	if (self.createMode and moho.gridOn) then
		moho:SnapToGrid(v)
	end
	table.insert(self.sketchPts, v)
	mouseEvent.view:DrawMe()
end

function LM_SketchBones:OnMouseMoved(moho, mouseEvent)
	if (self.selecting) then
		return
	elseif (not self.dragging) then
		local hoverBone = self:PickBone(moho, mouseEvent)
		if (self.hoverBone ~= hoverBone) then
			self.hoverBone = hoverBone
			mouseEvent.view:DrawMe()
		end
		return
	end

	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	self.constrainSketch = mouseEvent.shiftKey

	local v = LM.Vector2:new_local()
	v:Set(mouseEvent.vec)
	local testDistance = math.min(self.newBoneLength, 0.1)
	if (self.createMode) then
		if (moho.gridOn) then
			moho:SnapToGrid(v)
		end
		local dist = (v - self.sketchPts[#self.sketchPts]):Mag()
		if (dist < testDistance / 2.0) then
			return
		end
		self.sketchLength = self.sketchLength + (v - self.sketchPts[#self.sketchPts]):Mag()
		table.insert(self.sketchPts, v)
	else
		local dist = (v - self.sketchPts[#self.sketchPts]):Mag()
		if (dist < testDistance / 4.0) then
			return
		end
		if (self.allowBoneScaling or self.sketchLength < self.boneChainLength) then
			self.sketchLength = self.sketchLength + (v - self.sketchPts[#self.sketchPts]):Mag()
			table.insert(self.sketchPts, v)

			-- It seemed like a good idea to update the bones live as you drag the mouse.
			-- However, as the stroke starts out shorter than the bone chain, the bones go to sort of random angles until the stroke is long enough.
			-- It doesn't actually seem all that helpful. Better just to do the update on mouse up.
			--if (self.pickedBone >= 0) then
			--	self:RestoreTempAngles(moho, skel)
			--	self:AlignBonesWithPath(moho, skel)
			--end
		end
	end

	mouseEvent.view:DrawMe()
end

function LM_SketchBones:OnMouseUp(moho, mouseEvent)
	if (self.selecting) then
		self.selecting = false
		return
	end

	self.dragging = false
	local skel = moho:Skeleton()

	if (self.constrainSketch) then
		local startPt = self.sketchPts[1]
		local endPt = self.sketchPts[#self.sketchPts]
		local v = endPt - startPt
		if (math.abs(v.x) > math.abs(v.y)) then
			endPt.y = startPt.y
		else
			endPt.x = startPt.x
		end
		self.sketchPts = {}
		self.sketchLength = (endPt - startPt):Mag()
		table.insert(self.sketchPts, startPt)
		table.insert(self.sketchPts, endPt)
	end

	if (self.createMode) then
		self:CreateBonesOnPath(moho, skel)
	else
		if (skel == nil or self.pickedBone < 0) then
			self.sketchPts = {}
			self.pickedBone = -1
			return
		end

		self:RestoreTempAngles(moho, skel)
		self:AlignBonesWithPath(moho, skel)
		moho:NewKeyframe(CHANNEL_BONE)
		if (self.allowBoneScaling) then
			moho:NewKeyframe(CHANNEL_BONE_S)
		end
	end

	self.sketchPts = {}
	self.pickedBone = -1

	self.constrainSketch = false
	moho:UpdateSelectedChannels()
end

function LM_SketchBones:OnKeyDown(moho, keyEvent)
	LM_SelectBone:OnKeyDown(moho, keyEvent)
end

function LM_SketchBones:DrawMe(moho, view)
	if (moho:IsPlaying()) then
		return
	end
	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	if (moho.frame == 0) then
		self.createMode = true
	else
		self.createMode = false
	end

	local targetedBone = self.hoverBone
	local markerR = 6
	local v = LM.Vector2:new_local()
	local v2 = LM.Vector2:new_local()
	local g = view:Graphics()
	local layerMatrix = LM.Matrix:new_local()
	local vc1 = LM.ColorVector:new_local()
	local vc2 = LM.ColorVector:new_local()

	if (targetedBone < 0) then
		targetedBone = self.pickedBone
	end

	vc1:Set(MOHO.MohoGlobals.SelCol)
	vc2:Set(MOHO.MohoGlobals.BackCol)
	--vc1 = (vc1 * 3 + vc2 * 4) / 7
	vc2 = (vc1 + vc2) / 2
	local normOutlineCol = vc1:AsColorStruct()
	local normFillCol = vc2:AsColorStruct()
	local fadedOutlineCol = vc1:AsColorStruct()
	local fadedFillCol = vc2:AsColorStruct()
	fadedOutlineCol.a = 96
	fadedFillCol.a = 96

	moho.layer:GetFullTransform(moho.frame, layerMatrix, moho.document)
	g:Push()
	g:ApplyMatrix(layerMatrix)
	g:SetSmoothing(true)
	g:SetBezierTolerance(2)

	if (not self.createMode) then
		-- draw connections
		g:SetPenWidth(2)
		for i = 0, skel:CountBones() - 1 do
			local bone = skel:Bone(i)
			local drawBone = self:IsBonePickable(moho, skel, i, true)

			--if (bone.fParent >= 0) then
			--	drawBone = self:IsBonePickable(moho, skel, bone.fParent, true)
			--end

			local outlineCol = normOutlineCol
			local fillCol = normFillCol

			if (drawBone and targetedBone >= 0) then
				if (not skel:IsBoneIKChild(targetedBone, i)) then
					outlineCol = fadedOutlineCol
					fillCol = fadedFillCol
				end
			end
			if (drawBone) then
				g:SetColor(outlineCol)
				v:Set(0, 0)
				if (moho.frame == 0) then
					bone.fRestMatrix:Transform(v)
				else
					bone.fMovedMatrix:Transform(v)
				end
				--[[if (bone.fParent >= 0) then
					local parentBone = skel:Bone(bone.fParent)
					v2:Set(0, 0)
					if (moho.frame == 0) then
						parentBone.fRestMatrix:Transform(v2)
					else
						parentBone.fMovedMatrix:Transform(v2)
					end
					g:DrawLine(v.x, v.y, v2.x, v2.y)
				end]]
				local childCount = skel:CountBoneChildren(i, true)
				if (childCount == 0 or childCount > 1) then
					v2:Set(bone.fLength, 0)
					if (moho.frame == 0) then
						bone.fRestMatrix:Transform(v2)
					else
						bone.fMovedMatrix:Transform(v2)
					end
					g:DrawLine(v.x, v.y, v2.x, v2.y)
				elseif (childCount == 1) then
					local childBone = skel:Bone(skel:GetFirstChildBone(i))
					v2:Set(0, 0)
					if (moho.frame == 0) then
						childBone.fRestMatrix:Transform(v2)
					else
						childBone.fMovedMatrix:Transform(v2)
					end
					g:DrawLine(v.x, v.y, v2.x, v2.y)
				end
			end
		end
		g:SetPenWidth(1)

		-- draw handles
		for i = 0, skel:CountBones() - 1 do
			local bone = skel:Bone(i)
			local drawBone = self:IsBonePickable(moho, skel, i, true)

			local outlineCol = normOutlineCol
			local fillCol = normFillCol

			if (drawBone and targetedBone >= 0) then
				if (not skel:IsBoneIKChild(targetedBone, i)) then
					outlineCol = fadedOutlineCol
					fillCol = fadedFillCol
				end
			end
			if (drawBone) then
				v:Set(0, 0)
				if (moho.frame == 0) then
					bone.fRestMatrix:Transform(v)
				else
					bone.fMovedMatrix:Transform(v)
				end
				g:SetColor(fillCol)
				g:FillCirclePixelRadius(v, markerR)
				g:SetColor(outlineCol)
				g:FrameCirclePixelRadius(v, markerR)

				local endBone = false
				local childCount = skel:CountBoneChildren(i, true)
				if (childCount == 0) then
					endBone = true
				elseif (childCount == 1) then
					if (not self:IsBonePickable(moho, skel, skel:GetFirstChildBone(i), true)) then
						endBone = true
					end
				end
				if (endBone) then
					v:Set(bone.fLength, 0)
					if (moho.frame == 0) then
						bone.fRestMatrix:Transform(v)
					else
						bone.fMovedMatrix:Transform(v)
					end
					g:SetColor(fillCol)
					g:FillCirclePixelRadius(v, markerR)
					g:SetColor(outlineCol)
					g:FrameCirclePixelRadius(v, markerR)
				end
			end
		end
	end
	
	-- draw sketch curve
	if (self.dragging and (self.pickedBone >= 0 or self.createMode)) then
		g:SetColor(MOHO.MohoGlobals.SelCol)
		if (self.constrainSketch) then
			local v = self.sketchPts[#self.sketchPts] - self.sketchPts[1]
			if (math.abs(v.x) > math.abs(v.y)) then
				local y = self.sketchPts[1].y
				g:DrawLine(self.sketchPts[1].x, y, self.sketchPts[#self.sketchPts].x, y)
			else
				local x = self.sketchPts[1].x
				g:DrawLine(x, self.sketchPts[1].y, x, self.sketchPts[#self.sketchPts].y)
			end
		else
			for i = 1, #self.sketchPts - 1 do
				g:DrawLine(self.sketchPts[i].x, self.sketchPts[i].y, self.sketchPts[i + 1].x, self.sketchPts[i + 1].y)
			end
			if (not self.createMode and self.sketchLength < self.boneChainLengthForDrawing and #self.sketchPts > 10) then
				-- draw an extension off the end of the stroke to show there's more left to go
				local n = #self.sketchPts
				local v = self.sketchPts[n] - self.sketchPts[n - 10]
				v = v:Norm() * (self.boneChainLengthForDrawing - self.sketchLength)
				g:DrawLine(self.sketchPts[n].x, self.sketchPts[n].y, self.sketchPts[n].x + v.x, self.sketchPts[n].y + v.y)
			end
		end
	end

	g:Pop()
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_SketchBones.CHANGE = MOHO.MSG_BASE
LM_SketchBones.CHANGE_LENGTH = MOHO.MSG_BASE + 1

function LM_SketchBones:DoLayout(moho, layout)
	self.textL = LM.GUI.TextControl(0, "00.000", self.CHANGE_LENGTH, LM.GUI.FIELD_FLOAT, MOHO.Localize("/Scripts/Tool/SketchBones/NewBoneLength=New bone length:"))
	self.textL:SetWheelInc(0.01)
	layout:AddChild(self.textL)

	self.scaleCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SketchBones/ScaleBones=Scale bones"), self.CHANGE)
	layout:AddChild(self.scaleCheck)
end

function LM_SketchBones:UpdateWidgets(moho)
	self.textL:SetValue(self.newBoneLength)
	self.scaleCheck:SetValue(self.allowBoneScaling)
	if (moho.frame == 0) then
		self.textL:Enable(true)
		self.scaleCheck:Enable(false)
	else
		self.textL:Enable(false)
		self.scaleCheck:Enable(true)
	end
end

function LM_SketchBones:HandleMessage(moho, view, msg)
	if (msg == self.CHANGE) then
		self.allowBoneScaling = self.scaleCheck:Value()
	elseif (msg == self.CHANGE_LENGTH) then
		self.newBoneLength = self.textL:FloatValue()
		if (self.newBoneLength < 0.001) then
			self.newBoneLength = 0.001
			self.textL:SetValue(self.newBoneLength)
		elseif (self.newBoneLength > 100.0) then
			self.newBoneLength = 100.0
			self.textL:SetValue(self.newBoneLength)
		end
	end
end
