-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ShearLayer"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ShearLayer = {}

LM_ShearLayer.BASE_STR = 2330

function LM_ShearLayer:Name()
	return "Shear Layer"
end

function LM_ShearLayer:Version()
	return "6.0"
end

function LM_ShearLayer:Description()
	return MOHO.Localize("/Scripts/Tool/ShearLayer/Description=Shear layer (hold <shift> to constrain)")
end

function LM_ShearLayer:Creator()
	return "Lost Marble LLC"
end

function LM_ShearLayer:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ShearLayer/ShearLayer=Shear Layer"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ShearLayer.startVal = LM.Vector3:new_local()
LM_ShearLayer.matrix = LM.Matrix:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ShearLayer:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformLayer:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_ShearLayer:OnMouseDown(moho, mouseEvent)
	moho.document:PrepUndo(moho.layer, true)
	moho.document:SetDirty()

	self.startVal:Set(moho.layer.fShear.value)
	moho.layer.fShear:AddKey(moho.layerFrame)
	moho.layer:GetFullTransform(moho.frame, self.matrix, moho.document)

	mouseEvent.view:DrawMe()
end

function LM_ShearLayer:OnMouseMoved(moho, mouseEvent)
	local vec = mouseEvent.view:Point2Vec(mouseEvent.pt, self.matrix)
	local shearing = LM.Vector3:new_local()
	shearing:Set(self.startVal)
	local origin = moho.layer:Origin()

	-- shearing connected to actual drag amount
	local v1 = mouseEvent.startVec - origin
	local v2 = vec - origin

	local doShearX = true
	local doShearY = true
	local curVec = vec - mouseEvent.startVec --mouseEvent.vec - mouseEvent.startVec
	if (mouseEvent.shiftKey) then
		if (math.abs(curVec.x) > math.abs(curVec.y)) then
			doShearY = false
		else
			doShearX = false
		end
	end

	if (doShearX) then
		if (math.abs(v1.y) > 1e-6) then
			shearing.x = shearing.x + (v2.x - v1.x) / v1.y
		end
	end
	if (doShearY) then
		if (math.abs(v1.x) > 1e-6) then
			shearing.y = shearing.y + (v2.y - v1.y) / v1.x
		end
	end

	moho.layer.fShear:SetValue(moho.layerFrame, shearing)
	moho.document:DepthSort()

	mouseEvent.view:DrawMe()
end

function LM_ShearLayer:OnMouseUp(moho, mouseEvent)
	moho:NewKeyframe(CHANNEL_LAYER_SH)
	moho:UpdateUI()
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_ShearLayer.CHANGE = MOHO.MSG_BASE
LM_ShearLayer.RESET = MOHO.MSG_BASE + 1

function LM_ShearLayer:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ShearLayer/Shear=Shear:")))

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ShearLayer/X=X:")))
	self.shearX = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	layout:AddChild(self.shearX)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ShearLayer/Y=Y:")))
	self.shearY = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	layout:AddChild(self.shearY)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ShearLayer/Z=Z:")))
	self.shearZ = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	layout:AddChild(self.shearZ)

	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ShearLayer/Reset=Reset"), self.RESET))
end

function LM_ShearLayer:UpdateWidgets(moho)
	self.shearX:SetValue(moho.layer.fShear.value.x)
	self.shearY:SetValue(moho.layer.fShear.value.y)
	self.shearZ:SetValue(moho.layer.fShear.value.z)
end

function LM_ShearLayer:HandleMessage(moho, view, msg)
	local newVal = LM.Vector3:new_local()

	if (msg == self.RESET) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		if (moho.frame == 0) then
			newVal:Set(0, 0, 0)
			moho.layer.fShear:SetValue(0, newVal)
		else
			newVal = moho.layer.fShear:GetValue(0)
			moho.layer.fShear:SetValue(moho.layerFrame, newVal)
		end
		self:UpdateWidgets(moho)
		moho:NewKeyframe(CHANNEL_LAYER_SH)
		moho:UpdateUI()
	elseif (msg == self.CHANGE) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		newVal.x = self.shearX:FloatValue()
		newVal.y = self.shearY:FloatValue()
		newVal.z = self.shearZ:FloatValue()
		local vec = moho.layer.fShear:GetValue(moho.layerFrame) - newVal
		if (vec:Mag() > 0.0001) then
			moho.layer.fShear:SetValue(moho.layerFrame, newVal)
			moho:NewKeyframe(CHANNEL_LAYER_SH)
			moho:UpdateUI()
		end
	end
end
