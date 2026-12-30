-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Force"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Force = {}

function LM_Force:Name()
	return "Force"
end

function LM_Force:Version()
	return "13.5"
end

function LM_Force:Description()
	return MOHO.Localize("/Scripts/Tool/Force/Description=Adjust wind and gravity settings in the tool options bar")
end

function LM_Force:Creator()
	return "Lost Marble LLC"
end

function LM_Force:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Force/Force=Force"))
end

function LM_Force:LoadPrefs(prefs)
	-- self.lassoMode = prefs:GetBool("LM_Force.lassoMode", false)
end

function LM_Force:SavePrefs(prefs)
	-- prefs:SetBool("LM_Force.lassoMode", self.lassoMode)
end

function LM_Force:ResetPrefs()
	-- self.lassoMode = false
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Force.dragging = false
LM_Force.interactiveAngle = 0
LM_Force.lastVec = LM.Vector2:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Force:ShouldUseParentSkeleton(moho)
	if (not moho.layer:IsBoneType()) then
		return true
	end
	return false
end

function LM_Force:IsEnabled(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return false
	end
	if (skel:CountBones() < 1) then
		return false
	end
	return true
end

function LM_Force:IsRelevant(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		return false
	end
	return true
end

function LM_Force:OnMouseDown(moho, mouseEvent)
	local boneLayer = moho:LayerAsBone(moho.layer)
	if (boneLayer == nil) then
		return
	end

	self.dragging = true

	moho.document:PrepUndo(layer)
	moho.document:SetDirty()

	self.interactiveAngle = boneLayer.fWindDirection.value

	self.lastVec:Set(mouseEvent.vec)
end

function LM_Force:OnMouseMoved(moho, mouseEvent)
	local boneLayer = moho:LayerAsBone(moho.layer)
	if (boneLayer == nil) then
		return
	end
	if (not self.dragging) then
		return
	end

	local origin = LM.Vector2:new_local()
	local v1 = self.lastVec - origin
	local v2 = mouseEvent.vec - origin

	v2:Rotate(-math.atan(v1.y, v1.x))
	self.interactiveAngle = self.interactiveAngle + math.atan(v2.y, v2.x);

	local windFrame = moho.layerFrame

	if (moho:IsPlaying()) then
		local id = boneLayer.fWindDirection:GetClosestKeyID(windFrame)
		windFrame = boneLayer.fWindDirection:GetKeyWhen(id)
	end
	boneLayer.fWindDirection:SetValue(windFrame, self.interactiveAngle)
	if (not moho:IsPlaying()) then
		moho.layer:UpdateCurFrame()
		moho:NewKeyframe(CHANNEL_BONE_WIND_DIR)
	end

	self.lastVec:Set(mouseEvent.vec)
	mouseEvent.view:DrawMe()
end

function LM_Force:OnMouseUp(moho, mouseEvent)
	if (not self.dragging) then
		return
	end

	moho:NewKeyframe(CHANNEL_BONE_WIND_DIR)

	moho:UpdateUI()
	self.dragging = false
end

function LM_Force:OnKeyDown(moho, keyEvent)
end

function LM_Force:DrawMe(moho, view)
	local boneLayer = moho:LayerAsBone(moho.layer)
	if (boneLayer == nil or math.abs(boneLayer.fWindStrength.value) < 0.1) then
		return
	end

	local g = view:Graphics()
	local origin = LM.Vector2:new_local()
	local matrix = LM.Matrix:new_local()
	local v1 = LM.Vector2:new_local()
	local v2 = LM.Vector2:new_local()

	boneLayer:GetFullTransform(moho.frame, matrix, moho.document)

	local centerPt = LM.Point:new_local()
	centerPt:Set(100, 100)
	local centerVec = view:Point2Vec(centerPt, matrix)
	
	g:Push()
	g:ApplyMatrix(matrix)
	g:Translate(centerVec.x, centerVec.y)
	local s = 1.0 / g:CurrentScale(false)
	g:Scale(s, s)

	local arrowLen = 0.4
	if (self.dragging) then
		arrowLen = arrowLen * boneLayer.fWindStrength.value / 500.0
	else
		arrowLen = arrowLen * boneLayer:EvaluateWindTurbulentStrength(origin) / 500.0
	end

	local arrowAngle = 0.0
	if (self.dragging) then
		arrowAngle = boneLayer.fWindDirection.value
	else
		arrowAngle = boneLayer:EvaluateWindTurbulentAngle(origin)
	end

	if (arrowLen < 0.0) then
		arrowAngle = arrowAngle + math.pi
		arrowLen = -arrowLen
	end

	g:Rotate(arrowAngle)

	local arrowWidth = 0.01 --arrowLen / 4.0
	g:SetColor(255, 0, 0, 128)
	g:BeginShape()
	v1:Set(-arrowLen, arrowWidth) v2:Set(arrowLen, arrowWidth) g:AddLine(v1, v2)
	v1:Set(v2) v2:Set(arrowLen, arrowWidth * 4.0) g:AddLine(v1, v2)
	v1:Set(v2) v2:Set(arrowLen + arrowWidth * 4.0, 0.0) g:AddLine(v1, v2)
	v1:Set(v2) v2:Set(arrowLen, -arrowWidth * 4.0) g:AddLine(v1, v2)
	v1:Set(v2) v2:Set(arrowLen, -arrowWidth) g:AddLine(v1, v2)
	v1:Set(v2) v2:Set(-arrowLen, -arrowWidth) g:AddLine(v1, v2)
	v1:Set(v2) v2:Set(-arrowLen, arrowWidth) g:AddLine(v1, v2)
	g:EndShape()

	g:Pop()
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_Force.DIRECTION = MOHO.MSG_BASE
LM_Force.STRENGTH = MOHO.MSG_BASE + 1
LM_Force.TURB = MOHO.MSG_BASE + 2
LM_Force.GRAV_STRENGTH = MOHO.MSG_BASE + 3
LM_Force.GRAV_DIRECTION = MOHO.MSG_BASE + 4

function LM_Force:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Force/Direction=Direction:")))
	self.direction = LM.GUI.AngleWidget(self.DIRECTION, true)
	self.direction:AllowWrapAround(true)
	layout:AddChild(self.direction)

	self.strength = LM.GUI.TextControl(0, "00.000", self.STRENGTH, LM.GUI.FIELD_FLOAT, MOHO.Localize("/Scripts/Tool/Force/Strength=Strength:"))
	self.strength:SetWheelInc(1)
	layout:AddChild(self.strength)

	self.turbulentAmplitude = LM.GUI.TextControl(0, "00.000", self.TURB, LM.GUI.FIELD_UFLOAT, MOHO.Localize("/Scripts/Tool/Force/TurbulentAmplitude=Turbulent amplitude:"))
	self.turbulentAmplitude:SetWheelInc(1)
	layout:AddChild(self.turbulentAmplitude)

	self.turbulentFrequency = LM.GUI.TextControl(0, "00.000", self.TURB, LM.GUI.FIELD_UFLOAT, MOHO.Localize("/Scripts/Tool/Force/TurbulentFrequency=Turbulent frequency:"))
	self.turbulentFrequency:SetWheelInc(1)
	layout:AddChild(self.turbulentFrequency)

	layout:AddPadding()
	layout:AddChild(LM.GUI.Divider(true), LM.GUI.ALIGN_FILL)
	layout:AddPadding()

	self.gravityStrength = LM.GUI.TextControl(0, "00.000", self.GRAV_STRENGTH, LM.GUI.FIELD_FLOAT, MOHO.Localize("/Scripts/Tool/Force/GravityStrength=Gravity strength:"))
	self.gravityStrength:SetPercentageMode(true)
	layout:AddChild(self.gravityStrength)
	
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Force/GravityDirection=Gravity direction:")))
	self.gravityDirection = LM.GUI.AngleWidget(self.GRAV_DIRECTION, true)
	self.gravityDirection:AllowWrapAround(true)
	layout:AddChild(self.gravityDirection)
end

function LM_Force:UpdateWidgets(moho)
	local boneLayer = moho:LayerAsBone(moho.layer)
	if (boneLayer == nil) then
		return
	end

	self.direction:SetValue(boneLayer.fWindDirection.value)
	self.strength:SetValue((boneLayer.fWindStrength.value / 500.0) * 100.0)
	self.turbulentAmplitude:SetValue((boneLayer.fWindTurbulentAmplitude.value / 2.0) * 100.0)
	self.turbulentFrequency:SetValue((boneLayer.fWindTurbulentFrequency.value / 10.0) * 100.0)
	self.gravityStrength:SetValue(boneLayer.fGravityStrength.value / 10.0)
	self.gravityDirection:SetValue(boneLayer.fGravityDirection.value)
end

function LM_Force:HandleMessage(moho, view, msg)
	local boneLayer = moho:LayerAsBone(moho.layer)
	if (boneLayer == nil) then
		return
	end

	local windFrame = moho.layerFrame
	local gravFrame = moho.layerFrame

	if (msg == self.DIRECTION) then
		if (moho:IsPlaying()) then
			local id = boneLayer.fWindDirection:GetClosestKeyID(windFrame)
			windFrame = boneLayer.fWindDirection:GetKeyWhen(id)
		end
		moho.document:PrepUndo(boneLayer, true)
		moho.document:SetDirty()
		boneLayer.fWindDirection:SetValue(windFrame, self.direction:Value())
		if (not moho:IsPlaying()) then
			moho.layer:UpdateCurFrame()
			moho:NewKeyframe(CHANNEL_BONE_WIND_DIR)
		end
	elseif (msg == self.STRENGTH) then
		if (moho:IsPlaying()) then
			local id = boneLayer.fWindStrength:GetClosestKeyID(windFrame)
			windFrame = boneLayer.fWindStrength:GetKeyWhen(id)
		end
		moho.document:PrepUndo(boneLayer, true)
		moho.document:SetDirty()
		local f = self.strength:FloatValue()
		if (f > 100) then
			f = 100
			self.strength:SetValue(f)
		elseif (f < -100) then
			f = -100
			self.strength:SetValue(f)
		end
		boneLayer.fWindStrength:SetValue(windFrame, (f / 100.0) * 500.0)
		if (not moho:IsPlaying()) then
			moho.layer:UpdateCurFrame()
			moho:NewKeyframe(CHANNEL_BONE_WIND_STRENGTH)
		end
	elseif msg == self.TURB then
		if (moho:IsPlaying()) then
			local id = boneLayer.fWindTurbulentAmplitude:GetClosestKeyID(windFrame)
			windFrame = boneLayer.fWindTurbulentAmplitude:GetKeyWhen(id)
		end
		moho.document:PrepUndo(boneLayer, true)
		moho.document:SetDirty()
		f = self.turbulentAmplitude:FloatValue()
		if (f > 100) then
			f = 100
			self.turbulentAmplitude:SetValue(f)
		end
		boneLayer.fWindTurbulentAmplitude:SetValue(windFrame, (f / 100.0) * 2.0)
		f = self.turbulentFrequency:FloatValue()
		if (f > 100) then
			f = 100
			self.turbulentFrequency:SetValue(f)
		end
		boneLayer.fWindTurbulentFrequency:SetValue(windFrame, (f / 100.0) * 10.0)
		if (not moho:IsPlaying()) then
			moho.layer:UpdateCurFrame()
			moho:NewKeyframe(CHANNEL_BONE_WIND_TURBULENCE)
		end
	elseif (msg == self.GRAV_STRENGTH) then
		if (moho:IsPlaying()) then
			local id = boneLayer.fGravityStrength:GetClosestKeyID(gravFrame)
			gravFrame = boneLayer.fGravityStrength:GetKeyWhen(id)
		end
		moho.document:PrepUndo(boneLayer, true)
		moho.document:SetDirty()
		boneLayer.fGravityStrength:SetValue(gravFrame, self.gravityStrength:FloatValue() * 10.0)
		if (not moho:IsPlaying()) then
			moho.layer:UpdateCurFrame()
			moho:NewKeyframe(CHANNEL_BONE_GRAVITY_STRENGTH)
		end
	elseif (msg == self.GRAV_DIRECTION) then
		if (moho:IsPlaying()) then
			local id = boneLayer.fGravityDirection:GetClosestKeyID(gravFrame)
			gravFrame = boneLayer.fGravityDirection:GetKeyWhen(id)
		end
		moho.document:PrepUndo(boneLayer, true)
		moho.document:SetDirty()
		boneLayer.fGravityDirection:SetValue(gravFrame, self.gravityDirection:Value())
		if (not moho:IsPlaying()) then
			moho.layer:UpdateCurFrame()
			moho:NewKeyframe(CHANNEL_BONE_GRAVITY_DIR)
		end
	end
end
