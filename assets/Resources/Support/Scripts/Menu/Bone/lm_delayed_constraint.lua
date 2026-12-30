-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_DelayedConstraint"

-- **************************************************
-- General information about this script
-- **************************************************

LM_DelayedConstraint = {}

LM_DelayedConstraint.BASE_STR = 2495

function LM_DelayedConstraint:Name()
	return "Delayed Constraints"
end

function LM_DelayedConstraint:Version()
	return "14.0"
end

function LM_DelayedConstraint:Description()
	return MOHO.Localize("/Scripts/Menu/DelayedRotation/Description=Set up bone constraints with parents, but with a delay.")
end

function LM_DelayedConstraint:Creator()
	return "Lost Marble LLC"
end

function LM_DelayedConstraint:UILabel()
	return(MOHO.Localize("/Scripts/Menu/DelayedRotation/DelayedConstraint=Delayed Constraints..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_DelayedConstraint.percent = 1
LM_DelayedConstraint.frameDelay = 4
LM_DelayedConstraint.constraintType = 0 -- 0:rotation 1:translation 2:scale

-- **************************************************
-- Delayed Rotation dialog
-- **************************************************

local LM_DelayedConstraintDialog = {}

function LM_DelayedConstraintDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/DelayedRotation/Title=Delayed Constraints"), LM_DelayedConstraintDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/DelayedRotation/ConstraintPercent=Constraint percent")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/DelayedRotation/FrameDelay=Frame delay")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.percent = LM.GUI.TextControl(0, "000.0000", 0, LM.GUI.FIELD_FLOAT)
			d.percent:SetPercentageMode(true)
			l:AddChild(d.percent)
			d.frameDelay = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_INT)
			d.frameDelay:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.frameDelay)
		l:Pop()
	l:Pop()

	d.rotation = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/DelayedRotation/Rotation=Rotation"))
	l:AddChild(d.rotation, LM.GUI.ALIGN_LEFT)
	d.translation = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/DelayedRotation/Translation=Translation"))
	l:AddChild(d.translation, LM.GUI.ALIGN_LEFT)
	d.scale = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/DelayedRotation/Scale=Scale"))
	l:AddChild(d.scale, LM.GUI.ALIGN_LEFT)

	return d
end

function LM_DelayedConstraintDialog:UpdateWidgets()
	self.percent:SetValue(LM_DelayedConstraint.percent)
	self.frameDelay:SetValue(LM_DelayedConstraint.frameDelay)
	if (LM_DelayedConstraint.constraintType == 0) then
		self.rotation:SetValue(true)
		self.translation:SetValue(false)
		self.scale:SetValue(false)
	elseif (LM_DelayedConstraint.constraintType == 1) then
		self.rotation:SetValue(false)
		self.translation:SetValue(true)
		self.scale:SetValue(false)
	else
		self.rotation:SetValue(false)
		self.translation:SetValue(false)
		self.scale:SetValue(true)
	end
end

function LM_DelayedConstraintDialog:OnValidate()
	local b = true
	-- if (not self:Validate(self.startFrame, 0, 1000000)) then
	-- 	b = false
	-- end
	-- if (not self:Validate(self.endFrame, self.startFrame:IntValue() + 1, 1000000)) then
	-- 	b = false
	-- end
	return b
end

function LM_DelayedConstraintDialog:OnOK()
	LM_DelayedConstraint.percent = self.percent:FloatValue()
	LM_DelayedConstraint.frameDelay = self.frameDelay:IntValue()
	if (self.rotation:Value()) then
		LM_DelayedConstraint.constraintType = 0
	elseif (self.scale:Value()) then
		LM_DelayedConstraint.constraintType = 2
	else
		LM_DelayedConstraint.constraintType = 1
	end
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_DelayedConstraint:IsEnabled(moho)
	if (not moho.layer:IsBoneType()) then
		return false
	end
	if (moho:CountSelectedBones() < 1) then
		return false
	end
	return true
end

function LM_DelayedConstraint:Run(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return
	end

	local dlog = LM_DelayedConstraintDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)
		if (bone.fSelected and bone.fParent >= 0) then
			if (self.constraintType == 0) then
				bone.fAngleControlParent = bone.fParent
				bone.fAngleControlScale = self.percent
				bone.fAngleControlDelay = self.frameDelay
			elseif (self.constraintType == 1) then
				bone.fPosControlParent = bone.fParent
				bone.fPosControlScale:Set(self.percent, self.percent)
				bone.fPosControlDelay = self.frameDelay
			elseif (self.constraintType == 2) then
				bone.fScaleControlParent = bone.fParent
				bone.fScaleControlScale = self.percent
				bone.fScaleControlDelay = self.frameDelay
			end
		end
	end
end
