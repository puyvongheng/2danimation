-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_RotateLayerXY"

-- **************************************************
-- General information about this script
-- **************************************************

LM_RotateLayerXY = {}

LM_RotateLayerXY.BASE_STR = 2250

function LM_RotateLayerXY:Name()
	return "Rotate Layer XY"
end

function LM_RotateLayerXY:Version()
	return "6.0"
end

function LM_RotateLayerXY:Description()
	return MOHO.Localize("/Scripts/Tool/RotateLayerXY/Description=Rotate layer around the X and Y axes (3D rotation) (hold <shift> to constrain, <alt> to snap)")
end

function LM_RotateLayerXY:Creator()
	return "Lost Marble LLC"
end

function LM_RotateLayerXY:UILabel()
	return(MOHO.Localize("/Scripts/Tool/RotateLayerXY/RotateLayerXY=Rotate Layer XY"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_RotateLayerXY.startAngleX = 0
LM_RotateLayerXY.startAngleY = 0
LM_RotateLayerXY.hadXKey = false
LM_RotateLayerXY.hadYKey = false
LM_RotateLayerXY.modifiedX = false
LM_RotateLayerXY.modifiedY = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_RotateLayerXY:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformLayer:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_RotateLayerXY:OnMouseDown(moho, mouseEvent)
	moho.document:PrepUndo(moho.layer, true)
	moho.document:SetDirty()

	self.startAngleX = moho.layer.fRotationX.value
	self.startAngleY = moho.layer.fRotationY.value
	self.hadXKey = moho.layer.fRotationX:HasKey(moho.layerFrame)
	self.hadYKey = moho.layer.fRotationY:HasKey(moho.layerFrame)
	self.modifiedX = false
	self.modifiedY = false
--[[	if (not mouseEvent.shiftKey) then
		moho.layer.fRotationX:AddKey(moho.layerFrame)
		moho.layer.fRotationY:AddKey(moho.layerFrame)
		self.modifiedX = true
		self.modifiedY = true
	end]]

	mouseEvent.view:DrawMe()
end

function LM_RotateLayerXY:OnMouseMoved(moho, mouseEvent)
	local angleX = self.startAngleX
	angleX = angleX + math.pi * (mouseEvent.pt.y - mouseEvent.startPt.y) / mouseEvent.view:Graphics():Height()
	local angleY = self.startAngleY
	angleY = angleY + math.pi * (mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width()

	if (mouseEvent.shiftKey) then
		if (math.abs(mouseEvent.pt.y - mouseEvent.startPt.y) > math.abs(mouseEvent.pt.x - mouseEvent.startPt.x)) then
			angleY = self.startAngleY
			self.modifiedX = true
			self.modifiedY = false
		else
			angleX = self.startAngleX
			self.modifiedX = false
			self.modifiedY = true
		end
	else
		self.modifiedX = true
		self.modifiedY = true
	end

	if (mouseEvent.altKey) then
		angleX = angleX / (math.pi / 4)
		angleX = (math.pi / 4) * LM.Round(angleX)
		angleY = angleY / (math.pi / 4)
		angleY = (math.pi / 4) * LM.Round(angleY)
	end

	moho.layer.fRotationX:SetValue(moho.layerFrame, angleX)
	moho.layer.fRotationY:SetValue(moho.layerFrame, angleY)
	moho.document:DepthSort()

	mouseEvent.view:DrawMe()
end

function LM_RotateLayerXY:OnMouseUp(moho, mouseEvent)
	if (self.modifiedX) then
		moho:NewKeyframe(CHANNEL_LAYER_ROT_X)
	elseif (not self.hadXKey) then
		moho.layer.fRotationX:DeleteKey(moho.layerFrame)
	end
	if (self.modifiedY) then
		moho:NewKeyframe(CHANNEL_LAYER_ROT_Y)
	elseif (not self.hadYKey) then
		moho.layer.fRotationY:DeleteKey(moho.layerFrame)
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_RotateLayerXY.CHANGE = MOHO.MSG_BASE
LM_RotateLayerXY.RESET = MOHO.MSG_BASE + 1

function LM_RotateLayerXY:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/RotateLayerXY/XRotation=X rotation:")))
	self.rotX = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	self.rotX:SetUnits(LM.GUI.UNIT_DEGREES)
	self.rotX:SetWheelInc(1)
	layout:AddChild(self.rotX)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/RotateLayerXY/YRotation=Y rotation:")))
	self.rotY = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	self.rotY:SetUnits(LM.GUI.UNIT_DEGREES)
	self.rotY:SetWheelInc(1)
	layout:AddChild(self.rotY)

	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/RotateLayerXY/Reset=Reset"), self.RESET))
end

function LM_RotateLayerXY:UpdateWidgets(moho)
	self.rotX:SetValue(math.deg(moho.layer.fRotationX.value))
	self.rotY:SetValue(math.deg(moho.layer.fRotationY.value))
end

function LM_RotateLayerXY:HandleMessage(moho, view, msg)
	local newVal = 0

	if (msg == self.RESET) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		if (moho.frame == 0) then
			newVal = 0
			moho.layer.fRotationX:SetValue(0, newVal)
			moho.layer.fRotationY:SetValue(0, newVal)
		else
			newVal = moho.layer.fRotationX:GetValue(0)
			moho.layer.fRotationX:SetValue(moho.layerFrame, newVal)
			newVal = moho.layer.fRotationY:GetValue(0)
			moho.layer.fRotationY:SetValue(moho.layerFrame, newVal)
		end
		self:UpdateWidgets(moho)
		moho:NewKeyframe(CHANNEL_LAYER_ROT_X)
		moho:NewKeyframe(CHANNEL_LAYER_ROT_Y)
	elseif (msg == self.CHANGE) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		newVal = math.rad(self.rotX:FloatValue())
		local d = moho.layer.fRotationX:GetValue(moho.layerFrame) - newVal
		if (math.abs(d) > 0.0001) then
			moho.layer.fRotationX:SetValue(moho.layerFrame, newVal)
			moho:NewKeyframe(CHANNEL_LAYER_ROT_X)
		end

		newVal = math.rad(self.rotY:FloatValue())
		local d = moho.layer.fRotationY:GetValue(moho.layerFrame) - newVal
		if (math.abs(d) > 0.0001) then
			moho.layer.fRotationY:SetValue(moho.layerFrame, newVal)
			moho:NewKeyframe(CHANNEL_LAYER_ROT_Y)
		end
	end
end
