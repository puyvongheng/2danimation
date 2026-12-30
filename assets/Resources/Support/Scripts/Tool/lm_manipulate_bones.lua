-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ManipulateBones"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ManipulateBones = {}

LM_ManipulateBones.BASE_STR = 2150

function LM_ManipulateBones:Name()
	return "Manipulate Bones"
end

function LM_ManipulateBones:Version()
	return "6.0"
end

function LM_ManipulateBones:IsBeginnerScript()
	return true
end

function LM_ManipulateBones:Description()
	return MOHO.Localize("/Scripts/Tool/ManipulateBones/Description=Manipulate a group of bones (using inverse kinematics) (hold <alt> to rotate a single bone)")
end

function LM_ManipulateBones:BeginnerDescription()
	return MOHO.Localize("/Scripts/Tool/ManipulateBones/BeginnerDescription=Click and drag on bones to manipulate a character. At Frame 0 in the Timeline, you can test how the bones work without creating an animation. At frames greater than 0, moving the bones will introduce a keyframe for animation.")
end

function LM_ManipulateBones:BeginnerDisabledDescription()
	return MOHO.Localize("/Scripts/Tool/ManipulateBones/BeginnerDisabledDescription=You need to have a character with bones loaded to be able to use this tool. To load a pre-rigged character that is ready to be animated, go to Library > Characters and double-click on the character of your choice.")
end

function LM_ManipulateBones:Creator()
	return "Lost Marble LLC"
end

function LM_ManipulateBones:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ManipulateBones/ManipulateBones=Manipulate Bones"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ManipulateBones.selID = -1
LM_ManipulateBones.mode = 3 -- 0:translate, 1:rotate, 2:scale, 3:manipulate bones
LM_ManipulateBones.lastVec = LM.Vector2:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ManipulateBones:UseParentLayer(moho)
	if (moho.layer:IsBoneType()) then
		return false
	end
	return true
end

function LM_ManipulateBones:Skeleton(moho)
	local skel = moho:Skeleton()
	if ((skel == nil) and (moho.frame == 0)) then
		skel = moho:ParentSkeleton() -- at frame 0, this tool acts as a bone tester, and can be used on the parent layer's skeleton
	end
	return skel
end

function LM_ManipulateBones:IsEnabled(moho)
	local skel = self:Skeleton(moho)
	if (skel == nil) then
		return false
	end
	if (skel:CountBones() < 1) then
		return false
	end
	if (moho.layer:CurrentAction() ~= "") then
		if (moho.layer:IsSmartBoneAction(moho.layer:CurrentAction())) then
			return false -- when setting up a smart bone, it's too easy to accidentally move multiple bones with this tool
		end
	end
	return true
end

function LM_ManipulateBones:IsRelevant(moho)
	local skel = self:Skeleton(moho)
	if (skel == nil) then
		return false
	end
	return true
end

function LM_ManipulateBones:OnMouseDown(moho, mouseEvent)
	local skel = self:Skeleton(moho)
	if (skel == nil) then
		return
	end

	local testMode = (moho.frame == 0)

	if (self:UseParentLayer(moho)) then
		-- bone manipulation must happen in the bone layer's coordinate system to make sense
		local parentM = LM.Matrix:new_local()
		moho.layer:ControllingBoneLayer():GetFullTransform(moho.frame, parentM, moho.document)
		mouseEvent.vec:Set(mouseEvent.view:Point2Vec(mouseEvent.pt, parentM))
		mouseEvent.startVec:Set(mouseEvent.view:Point2Vec(mouseEvent.startPt, parentM))
	end

	if (not testMode) then
		moho.document:SetDirty()
	end
	if (self:UseParentLayer(moho)) then
		moho.document:PrepUndo(moho.layer:ControllingBoneLayer(), true)
		self.selID = mouseEvent.view:PickBone(mouseEvent.pt, mouseEvent.vec, moho.layer:ControllingBoneLayer(), false)
	else
		moho.document:PrepUndo(moho.layer, true)
		self.selID = mouseEvent.view:PickBone(mouseEvent.pt, mouseEvent.vec, moho.layer, false)
	end

	self.mode = 3
	if (mouseEvent.altKey) then
		self.mode = 1
	elseif (self.selID >= 0 and skel:TargetOfBoneChain(self.selID, moho.layerFrame) >= 0 and not testMode) then
		self.selID = skel:TargetOfBoneChain(self.selID, moho.layerFrame)
	end

	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)

		if (testMode) then
			bone.fTempPos = bone.fPos
			bone.fTempAngle = bone.fAngle
			bone.fTempScale = bone.fScale
		else
			bone.fTempPos:Set(bone.fAnimPos:GetValue(moho.layerFrame))
			bone.fTempAngle = bone.fAnimAngle:GetValue(moho.layerFrame)
			bone.fTempScale = bone.fAnimScale:GetValue(moho.layerFrame)
		end
		if (i == self.selID) then
			bone.fSelected = true
			local isSmartBone = moho.layer:IsSmartBoneAction(bone:Name())
			if ((not mouseEvent.altKey) and (bone.fParent < 0) and ((not isSmartBone) or skel:IsBoneATarget(self.selID, moho.layerFrame))) then
				self.mode = 0
			elseif ((self:CountBoneChildren(skel, bone.fParent, true) > 1) or (bone.fFixedAngle)) then
				self.mode = 1
			end
			--if (testMode and self.mode == 0) then
			--	self.mode = 1 -- don't allow translation when in test mode
			--end
			if (not testMode) then
				if (self.mode == 0) then
					bone.fAnimPos:SetValue(moho.layerFrame, bone.fTempPos)
				elseif (self.mode == 1) then
					-- case 1: rotate an individual bone
						-- happens when:
						-- bone has no parent, or
						-- bone is one of multiple children
					bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAnimAngle:GetValue(moho.layerFrame))
				else
					-- case 2: interesting case - part of an only-child chain - use IK solver
					self.boneStartAngles = {}
					self.boneStartActualAngles = {}
					table.insert(self.boneStartAngles, bone.fAnimAngle:GetValue(moho.layerFrame))
					table.insert(self.boneStartActualAngles, bone.fAnimAngle.value)
					bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAnimAngle:GetValue(moho.layerFrame))
					bone.fAnimAngle.value = self.boneStartActualAngles[#self.boneStartAngles]
					while bone.fParent >= 0 do
						if (self:CountBoneChildren(skel, bone.fParent, true) > 1) then
							break
						end
						bone = skel:Bone(bone.fParent)
						table.insert(self.boneStartAngles, bone.fAnimAngle:GetValue(moho.layerFrame))
						table.insert(self.boneStartActualAngles, bone.fAnimAngle.value)
						bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAnimAngle:GetValue(moho.layerFrame))
						bone.fAnimAngle.value = self.boneStartActualAngles[#self.boneStartAngles]
					end
				end
			end
		else
			bone.fSelected = false
		end
	end

	moho:UpdateBonePointSelection()
	mouseEvent.view:DrawMe()
	moho:UpdateSelectedChannels()
	self.lastVec:Set(mouseEvent.vec)
end

function LM_ManipulateBones:OnMouseMoved(moho, mouseEvent)
	local skel = self:Skeleton(moho)
	if ((skel == nil) or (self.selID < 0)) then
		return
	end

	local riggingFrame = 0
	local testMode = (moho.frame == 0)

	if (self:UseParentLayer(moho)) then
		-- bone manipulation must happen in the bone layer's coordinate system to make sense
		local parentM = LM.Matrix:new_local()
		moho.layer:ControllingBoneLayer():GetFullTransform(moho.frame, parentM, moho.document)
		mouseEvent.vec:Set(mouseEvent.view:Point2Vec(mouseEvent.pt, parentM))
		mouseEvent.startVec:Set(mouseEvent.view:Point2Vec(mouseEvent.startPt, parentM))
	end

	local bone = skel:Bone(self.selID)

	if (self.mode == 0) then
		-- case 0: translate an individual bone
		bone.fPos = bone.fTempPos
		skel:UpdateBoneMatrix(self.selID)

		local offset = mouseEvent.vec - mouseEvent.startVec
	
		local boneVec = LM.Vector2:new_local()
		local inverseM = LM.Matrix:new_local()

		local parent = nil
		boneVec:Set(0, 0)
		if (bone.fParent >= 0) then
			parent = skel:Bone(bone.fParent)
			parent.fMovedMatrix:Transform(boneVec)
		end
		boneVec = boneVec + offset
		if (parent) then
			inverseM:Set(parent.fMovedMatrix)
			inverseM:Invert()
			inverseM:Transform(boneVec)
		end

		if (mouseEvent.shiftKey) then
			if (math.abs(boneVec.x) > math.abs(boneVec.y)) then
				boneVec.y = 0
			else
				boneVec.x = 0
			end
		end

		local v = nil
		if (testMode) then
			v = bone.fTempPos + boneVec
		else
			v = bone.fPos + boneVec
		end
		if (moho.gridOn) then
			if (parent) then
				parent.fMovedMatrix:Transform(v)
			end
			moho:SnapToGrid(v)
			if (parent) then
				inverseM:Set(parent.fMovedMatrix)
				inverseM:Invert()
				inverseM:Transform(v)
			end
		end

		if (testMode) then
			bone.fPos:Set(v.x, v.y)
		else
			bone.fAnimPos:SetValue(moho.layerFrame, v)
		end
	elseif (self.mode == 1) then
		-- case 1: rotate an individual bone
			-- happens when:
			-- bone has no parent, or
			-- bone is one of multiple children
		local angleSign = 1.0
		if (not bone.fFixedAngle) then
			angleSign = bone:ParentalFlipFactor()
		end

		bone.fAngle = bone.fTempAngle
		skel:UpdateBoneMatrix(self.selID)

		local baseVec = LM.Vector2:new_local()

		baseVec:Set(0, 0)
		bone.fMovedMatrix:Transform(baseVec)
		local v1 = self.lastVec - baseVec
		local v2 = mouseEvent.vec - baseVec
		v2:Rotate(-math.atan(v1.y, v1.x))
		bone.fAngle = bone.fAngle + math.atan(v2.y, v2.x) * angleSign

		if (bone.fConstraints and (not bone.fFixedAngle)) then
			local min = bone.fAnimAngle:GetValue(riggingFrame)
			local max = min + bone.fMaxConstraint
			min = min + bone.fMinConstraint
			bone.fAngle = LM.Clamp(bone.fAngle, min, max)
		end
		bone.fTempAngle = bone.fAngle
		if (not testMode) then
			bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
		end
	else
		-- case 2: interesting case - part of an only-child chain - use IK solver
		skel:UpdateBoneMatrix(self.selID)

		local tipVec = LM.Vector2:new_local()

		tipVec:Set(bone.fLength, 0)
		bone.fMovedMatrix:Transform(tipVec)
		tipVec = tipVec + (mouseEvent.vec - self.lastVec)

		skel:IKAngleSolver(self.selID, tipVec)
		if (not testMode) then
			local boneID = 1
			bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle - (self.boneStartActualAngles[boneID] - self.boneStartAngles[boneID]))
			bone.fAnimAngle.value = bone.fAngle
			boneID = boneID + 1
			while bone.fParent >= 0 do
				if (self:CountBoneChildren(skel, bone.fParent, true) > 1) then
					break
				end
				local parentBone = skel:Bone(bone.fParent)
				if (parentBone.fAngleControlParent >= 0 or
					parentBone.fPosControlParent >= 0 or
					parentBone.fScaleControlParent >= 0 or
					parentBone:AreDynamicsActive() or
					parentBone.fFixedAngle or
					parentBone.fIgnoredByIK) then
					break
				end
				bone = skel:Bone(bone.fParent)
				bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle - (self.boneStartActualAngles[boneID] - self.boneStartAngles[boneID]))
				bone.fAnimAngle.value = bone.fAngle
				boneID = boneID + 1
			end
		end
	end

	skel:UpdateBoneMatrix()
	if (not testMode) then
		moho.layer:UpdateCurFrame()
	end
	mouseEvent.view:DrawMe()
	self.lastVec:Set(mouseEvent.vec)
end

function LM_ManipulateBones:OnMouseUp(moho, mouseEvent)
	local skel = self:Skeleton(moho)
	if ((skel == nil) or (self.selID < 0)) then
		return
	end

	local testMode = (moho.frame == 0)

	if ((self.selID >= 0) and (not testMode)) then
		moho.layer:UpdateCurFrame()
		if (self.mode == 0) then
		moho:NewKeyframe(CHANNEL_BONE_T)
		moho:UpdateUI()
		else
			moho:NewKeyframe(CHANNEL_BONE)
		end
	end

	self.selID = -1
end

function LM_ManipulateBones:OnInputDeviceEvent(moho, deviceEvent)
	local skel = self:Skeleton(moho)
	if (skel == nil) then
		return false
	end

	local riggingFrame = 0

	if (deviceEvent.inputData:GetString("DeviceType") == "Wacom Multitouch") then
		if (deviceEvent.inputData:GetBool("IntegratedDisplay") == false) then
			return false
		end
		local mtState = deviceEvent.inputData:GetInt("MultitouchState")
		local testMode = (moho.frame == 0)
		local mtMousePt = deviceEvent.inputData:GetPoint("MultitouchCenterPoint")
		local mtVec = deviceEvent.inputData:GetVector2("MultitouchCenterVector")
		local useParentLayer = self:UseParentLayer(moho)

		if (mtState == 1) then -- first finger down
			self.mtFingersTouching = 0 -- we'll get the correct number on the next event
			self.mtStartPt = deviceEvent.inputData:GetPoint("MultitouchCenterPoint")
			self.mtStartVec = deviceEvent.inputData:GetVector2("MultitouchCenterVector")
			self.mtFingerBones = {} -- clear out the list of finger-controlled bones
		end

		if (useParentLayer) then
			-- bone manipulation must happen in the bone layer's coordinate system to make sense
			local parentM = LM.Matrix:new_local()
			moho.layer:ControllingBoneLayer():GetFullTransform(moho.frame, parentM, moho.document)
			mtVec:Set(mouseEvent.view:Point2Vec(mtMousePt, parentM))
			if (mtState == 1) then
				self.mtStartVec:Set(mouseEvent.view:Point2Vec(self.mtStartPt, parentM))
			end
		end

		if (mtState == 1) then -- first finger down
			if (not testMode) then
				moho.document:SetDirty()
			end
			if (self:UseParentLayer(moho)) then
				moho.document:PrepUndo(moho.layer:ControllingBoneLayer(), true)
				self.selID = deviceEvent.view:PickBone(self.mtStartPt, mtVec, moho.layer:ControllingBoneLayer(), false)
			else
				moho.document:PrepUndo(moho.layer, true)
				self.selID = deviceEvent.view:PickBone(self.mtStartPt, mtVec, moho.layer, false)
			end
			
			self.mode = 3
			
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
		
				bone.fTempPos = bone.fPos
				bone.fTempAngle = bone.fAngle
				if (i == self.selID) then
					bone.fSelected = true
					if ((bone.fParent < 0) or (self:CountBoneChildren(skel, bone.fParent, true) > 1) or (bone.fFixedAngle)) then
						self.mode = 1
					elseif (math.abs(bone.fAnimAngle:GetValue(moho.layerFrame) - bone.fAnimAngle.value) > 0.0001) then
						self.mode = 1
					elseif (math.abs(bone.fAnimScale:GetValue(moho.layerFrame) - bone.fAnimScale.value) > 0.0001) then
						self.mode = 1
					end
					if (not testMode) then
						if (self.mode == 1) then
							-- case 1: rotate an individual bone
								-- happens when:
								-- bone has no parent, or
								-- bone is one of multiple children
							bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
						else
							-- case 2: interesting case - part of an only-child chain - use IK solver
							bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
							while bone.fParent >= 0 do
								if (self:CountBoneChildren(skel, bone.fParent, true) > 1) then
									break
								end
								bone = skel:Bone(bone.fParent)
								bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
							end
						end
					end
				else
					bone.fSelected = false
				end
			end
			
			moho:UpdateBonePointSelection()
			moho:UpdateSelectedChannels()
			self.lastVec:Set(mtVec)
		elseif (mtState == 3 and self.selID >= 0) then -- last finger up
			self.mtFingersTouching = 0
		
			if (not testMode) then
				moho.layer:UpdateCurFrame()
			end
			moho:UpdateUI()
			self.selID = -1
		elseif (mtState == 2 and self.selID >= 0) then -- dragging
			local fingersTouching = deviceEvent.inputData:GetInt("FingersTouching")
			if (fingersTouching ~= self.mtFingersTouching) then
				self.mtFingersTouching = fingersTouching
			end

			local bone = skel:Bone(self.selID)
		
			if (self.mode == 1) then
				-- case 1: rotate an individual bone
					-- happens when:
					-- bone has no parent, or
					-- bone is one of multiple children
				bone.fPos = bone.fTempPos
				bone.fAngle = bone.fTempAngle
				skel:UpdateBoneMatrix(self.selID)
		
				local baseVec = LM.Vector2:new_local()
		
				baseVec:Set(0, 0)
				bone.fMovedMatrix:Transform(baseVec)
				local v1 = self.lastVec - baseVec
				local v2 = mtVec - baseVec
				v2:Rotate(-math.atan(v1.y, v1.x))
				bone.fAngle = bone.fAngle + math.atan(v2.y, v2.x)
		
				if (bone.fConstraints and (not bone.fFixedAngle)) then
					local min = bone.fAnimAngle:GetValue(riggingFrame)
					local max = min + bone.fMaxConstraint
					min = min + bone.fMinConstraint
					bone.fAngle = LM.Clamp(bone.fAngle, min, max)
				end
				bone.fTempAngle = bone.fAngle
				if (not testMode) then
					bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
				end
			else
				-- case 2: interesting case - part of an only-child chain - use IK solver
				skel:UpdateBoneMatrix(self.selID)
		
				local tipVec = LM.Vector2:new_local()
		
				tipVec:Set(bone.fLength, 0)
				bone.fMovedMatrix:Transform(tipVec)
				tipVec = tipVec + (mtVec - self.lastVec)
		
				skel:IKAngleSolver(self.selID, tipVec)
				if (not testMode) then
					bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
					while bone.fParent >= 0 do
						if (self:CountBoneChildren(skel, bone.fParent, true) > 1) then
							break
						end
						bone = skel:Bone(bone.fParent)
						bone.fAnimAngle:SetValue(moho.layerFrame, bone.fAngle)
					end
				end
			end
		
			skel:UpdateBoneMatrix()
			if (not testMode) then
				moho.layer:UpdateCurFrame()
			end
			self.lastVec:Set(mtVec)
		end

		return true
	end

	return false
end

function LM_ManipulateBones:CountBoneChildren(skel, boneID, ignoreControlledBones)
	local n = 0
	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)
		if (bone.fParent == boneID) then
			n = n + 1
			if (ignoreControlledBones) then
				if (bone.fAngleControlParent >= 0 or bone.fPosControlParent >= 0 or bone.fScaleControlParent >= 0 or bone:AreDynamicsActive() or bone.fIgnoredByIK) then
					n = n - 1 -- ignore this bone, as it is not free to move by itself
				end
			end
		end
	end
	return n
end
