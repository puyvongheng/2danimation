-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_BonePhysics"

-- **************************************************
-- General information about this script
-- **************************************************

LM_BonePhysics = {}

LM_BonePhysics.BASE_STR = 2060
LM_BonePhysics.STR_LABEL = LM_BonePhysics.BASE_STR
LM_BonePhysics.STR_DESC = LM_BonePhysics.BASE_STR + 1
LM_BonePhysics.STR_SELECT = LM_BonePhysics.BASE_STR + 2
LM_BonePhysics.STR_STRENGTH = LM_BonePhysics.BASE_STR + 3

function LM_BonePhysics:Name()
	return "Bone Physics"
end

function LM_BonePhysics:Version()
	return "7.0"
end

function LM_BonePhysics:Description()
	return MOHO.Localize("/Scripts/Tool/BonePhysics/Description=Drag side to side to adjust the physics region of the selected bone")
end

function LM_BonePhysics:Creator()
	return "Lost Marble LLC"
end

function LM_BonePhysics:UILabel()
	return(MOHO.Localize("/Scripts/Tool/BonePhysics/BonePhysics=Bone Physics"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_BonePhysics.savedVal = 0

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_BonePhysics:IsEnabled(moho)
	if (moho:CountBones() < 1) then
		return false
	end
	if (moho.frame > 0) then
		return false
	end
	if (not moho.layer:IsPhysicsInEffect(moho.frame)) then
		return false
	end
	return true
end

function LM_BonePhysics:IsRelevant(moho)
	if (moho.frame > 0) then
		return false
	end
	local skel = moho:Skeleton()
	if (skel == nil) then
		return false
	end
	return true
end

function LM_BonePhysics:OnMouseDown(moho, mouseEvent)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	if (moho.frame == 0) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()
	end
	if (moho:CountSelectedBones() < 2) then
		for i = 0, skel:CountBones() - 1 do
			skel:Bone(i).fSelected = false
		end
		local id = mouseEvent.view:PickBone(mouseEvent.pt, mouseEvent.vec, moho.layer, false)
		skel:Bone(id).fSelected = true
	end

	self.savedVal = 0
	mouseEvent.view:DrawMe()
	moho:UpdateSelectedChannels()
end

function LM_BonePhysics:OnMouseMoved(moho, mouseEvent)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	local newVal = 10 * (mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width()

	if (moho.frame == 0) then
		for i = 0, skel:CountBones() - 1 do
			local bone = skel:Bone(i)
			if (bone.fSelected) then
				if (bone.fPhysicsRadius < 0) then
					bone.fPhysicsRadius = bone.fStrength
				end
				bone.fPhysicsRadius = bone.fPhysicsRadius - self.savedVal + newVal
				if (bone.fPhysicsRadius < 0) then
					bone.fPhysicsRadius = 0
				end
			end
		end
	end

	self.savedVal = newVal
	mouseEvent.view:DrawMe()
end

function LM_BonePhysics:OnKeyDown(moho, keyEvent)
	LM_SelectBone:OnKeyDown(moho, keyEvent)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_BonePhysics.CHANGE = MOHO.MSG_BASE
LM_BonePhysics.CHANGE_STRENGTH = MOHO.MSG_BASE + 1
LM_BonePhysics.CHANGE_MOTOR_SPEED = MOHO.MSG_BASE + 2
LM_BonePhysics.DUMMY = MOHO.MSG_BASE + 3
LM_BonePhysics.SELECTITEM = MOHO.MSG_BASE + 4

function LM_BonePhysics:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/BonePhysics/SelectBone=Select Bone"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/BonePhysics/BonePhysicsRegion=Bone physics region:")))
	self.strength = LM.GUI.TextControl(0, "00.0000", self.CHANGE_STRENGTH, LM.GUI.FIELD_UFLOAT)
	self.strength:SetWheelInc(0.1)
	layout:AddChild(self.strength)
	
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/BonePhysics/MotorSpeed=Motor speed:")))
	self.motorSpeed = LM.GUI.TextControl(0, "00.0000", self.CHANGE_MOTOR_SPEED, LM.GUI.FIELD_FLOAT)
	self.motorSpeed:SetWheelInc(0.1)
	layout:AddChild(self.motorSpeed)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/BonePhysics/MotorTorque=Motor torque:")))
	self.motorTorque = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_UFLOAT)
	self.motorTorque:SetWheelInc(0.1)
	layout:AddChild(self.motorTorque)

	self.autoReturnCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/BonePhysics/ReturnToNeutral=Return to neutral"), self.CHANGE)
	layout:AddChild(self.autoReturnCheck)

	self.lockTipCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/BonePhysics/LockTip=Lock tip"), self.CHANGE)
	layout:AddChild(self.lockTipCheck)
end

function LM_BonePhysics:UpdateWidgets(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	local selID = skel:SelectedBoneID()

	MOHO.BuildBoneMenu(self.menu, skel, self.SELECTITEM, self.DUMMY)

	if (moho:CountSelectedBones() > 0) then
		local selCount = 0
		local strength = 0
		local motorSpeed = 0
		local motorTorque = 0
		for i = 0, skel:CountBones() - 1 do
			local bone = skel:Bone(i)
			if (bone.fSelected) then
				selCount = selCount + 1
				if (bone.fPhysicsRadius < 0) then
					strength = strength + bone.fStrength
				else
					strength = strength + bone.fPhysicsRadius
				end
				motorSpeed = motorSpeed + bone.fPhysicsMotorSpeed.value
				motorTorque = motorTorque + bone.fPhysicsTorque
				self.autoReturnCheck:SetValue(bone.fPhysicsReturnToZero)
				self.lockTipCheck:SetValue(bone.fPhysicsLockTip)
			end
		end
		self.strength:SetValue(strength / selCount)
		self.motorSpeed:SetValue(math.deg(motorSpeed / selCount))
		self.motorTorque:SetValue((motorTorque / selCount) / 1000.0)
	else
		self.strength:SetValue("")
	end
end

function LM_BonePhysics:HandleMessage(moho, view, msg)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	if (msg == self.CHANGE) then
		if (moho:CountSelectedBones() > 0) then
			moho.document:PrepUndo(moho.layer, true)
			moho.document:SetDirty()
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected) then
					bone.fPhysicsTorque = self.motorTorque:FloatValue() * 1000.0
					bone.fPhysicsReturnToZero = self.autoReturnCheck:Value()
					bone.fPhysicsLockTip = self.lockTipCheck:Value()
				end
			end
			moho.layer:UpdateCurFrame()
		end
	elseif (msg == self.CHANGE_STRENGTH) then
		if (moho:CountSelectedBones() > 0) then
			moho.document:PrepUndo(moho.layer, true)
			moho.document:SetDirty()
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected) then
					bone.fPhysicsRadius = self.strength:FloatValue()
				end
			end
			moho.layer:UpdateCurFrame()
		end
	elseif (msg == self.CHANGE_MOTOR_SPEED) then
		if (moho:CountSelectedBones() > 0) then
			moho.document:PrepUndo(moho.layer, true)
			moho.document:SetDirty()
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected) then
					bone.fPhysicsMotorSpeed:SetValue(moho.layerFrame, math.rad(self.motorSpeed:FloatValue()))
				end
			end
			moho.layer:UpdateCurFrame()
			moho:NewKeyframe(CHANNEL_BONE_MOTOR)
		end
	elseif (msg >= self.SELECTITEM) then
		for i = 0, skel:CountBones() - 1 do
			skel:Bone(i).fSelected = (i == msg - self.SELECTITEM)
		end
		moho:UpdateUI()
	end
end
