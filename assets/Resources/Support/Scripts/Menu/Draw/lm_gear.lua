-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Gear"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Gear = {}

LM_Gear.BASE_STR = 2470

function LM_Gear:Name()
	return "Gear"
end

function LM_Gear:Version()
	return "10.0"
end

function LM_Gear:Description()
	return MOHO.Localize("/Scripts/Menu/Gear/Description=Creates a gear shape in the current layer, or a new layer.")
end

function LM_Gear:Creator()
	return "Lost Marble LLC"
end

function LM_Gear:UILabel()
	return(MOHO.Localize("/Scripts/Menu/Gear/Gear=Gear..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Gear.numCogs = 12
LM_Gear.innerRadius = 0.6
LM_Gear.taperedCogs = true
LM_Gear.newLayer = false

-- **************************************************
-- Gear dialog
-- **************************************************

local LM_GearDialog = {}

LM_GearDialog.UPDATE = MOHO.MSG_BASE

function LM_GearDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/Gear/Title=Gear"), LM_GearDialog)
	local l = d:GetLayout()

	d.moho = moho

	d.preview = MOHO.MeshPreview(200, 200)
	l:AddChild(d.preview)

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/Gear/NumberOfCogs=Number of cogs")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/Gear/InnerRadius=Inner radius")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.numCogs = LM.GUI.TextControl(0, "0.0000", LM_GearDialog.UPDATE, LM.GUI.FIELD_UINT)
			d.numCogs:SetConstantMessages(true)
			l:AddChild(d.numCogs)
			d.innerRadius = LM.GUI.TextControl(0, "0.0000", LM_GearDialog.UPDATE, LM.GUI.FIELD_UFLOAT)
			d.innerRadius:SetWheelInc(0.01)
			d.innerRadius:SetConstantMessages(true)
			l:AddChild(d.innerRadius)
		l:Pop()
	l:Pop()

	d.taperedCogs = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/Gear/TaperedCogs=Tapered cogs"), LM_GearDialog.UPDATE)
	l:AddChild(d.taperedCogs, LM.GUI.ALIGN_LEFT)

	d.newLayer = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/Gear/NewLayer=Create gear in new layer"))
	l:AddChild(d.newLayer, LM.GUI.ALIGN_LEFT)

	return d
end

function LM_GearDialog:UpdateWidgets()
	self.numCogs:SetValue(LM_Gear.numCogs)
	self.innerRadius:SetValue(LM_Gear.innerRadius)
	self.taperedCogs:SetValue(LM_Gear.taperedCogs)
	self.newLayer:SetValue(LM_Gear.newLayer)
	if (self.moho.layer:LayerType() == MOHO.LT_VECTOR) then
		self.newLayer:Enable(true)
	else
		self.newLayer:Enable(false)
	end
	self:UpdatePreview()
end

function LM_GearDialog:OnValidate()
	local b = true
	if (not self:Validate(self.numCogs, 3, 100)) then
		b = false
	end
	if (not self:Validate(self.innerRadius, 0, 0.75)) then
		b = false
	end
	return b
end

function LM_GearDialog:HandleMessage(what)
	if (what == self.UPDATE) then
		self:UpdatePreview()
	end
end

function LM_GearDialog:OnOK()
	LM_Gear.numCogs = self.numCogs:IntValue()
	LM_Gear.innerRadius = self.innerRadius:FloatValue()
	LM_Gear.newLayer = self.newLayer:Value()
end

function LM_GearDialog:UpdatePreview()
	local mesh = self.preview:Mesh()
	mesh:Clear()

	local numCogs = self.numCogs:IntValue()
	numCogs = LM.Clamp(numCogs, 3, 100)

	local innerRadius = self.innerRadius:FloatValue()
	innerRadius = LM.Clamp(innerRadius, 0, 0.75)

	LM_Gear.taperedCogs = self.taperedCogs:Value()

	LM_Gear:BuildGear(mesh, numCogs, innerRadius)
	self.preview:CreateShape(true)
	self.preview:Refresh()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Gear:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end

function LM_Gear:Run(moho)
	local dlog = LM_GearDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	if (LM_Gear.newLayer or (moho.layer:LayerType() ~= MOHO.LT_VECTOR)) then
		local layer = moho:CreateNewLayer(MOHO.LT_VECTOR)
		layer:SetName(MOHO.Localize("/Scripts/Menu/Gear/LayerName=Gear"))
	else
		moho.document:PrepUndo(moho.layer)
	end
	moho.document:SetDirty()

	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	self:BuildGear(mesh, self.numCogs, self.innerRadius)
	local shapeID = moho:CreateShape(true, false, 0)

	-- Sample code for how to add a gradient via Lua
	-- local v = LM.Vector2:new_local()
	-- local shape = mesh:Shape(shapeID)
	-- v:Set(-0.2, -0.2)
	-- shape.fEffectOffset:SetValue(0, v)
	-- shape.fEffectRotation:SetValue(0, -0.5)
	-- local col = LM.rgb_color:new_local()
	-- col.a = 255
	-- shape.fMyStyle:SetGradient(MOHO.GRADIENT_RADIAL)
	-- col.r = 155
	-- col.g = 64
	-- col.b = 64
	-- shape.fMyStyle:SetGradientColor(0, col)
	-- col.r = 203
	-- col.g = 204
	-- col.b = 69
	-- shape.fMyStyle:SetGradientColor(0.3, col)
	-- col.r = 75
	-- col.g = 130
	-- col.b = 83
	-- shape.fMyStyle:SetGradientColor(0.8, col)
	-- col.r = 79
	-- col.g = 42
	-- col.b = 96
	-- shape.fMyStyle:SetGradientColor(1, col)

	mesh:AddGroup(MOHO.Localize("/Scripts/Menu/Gear/GroupName=Gear"))
end

function LM_Gear:BuildGear(mesh, numCogs, innerRadius)
	local numPoints = numCogs * 4
	local oldNumPoints = mesh:CountPoints()
	local v = LM.Vector2:new_local()
	local dAngle = (math.pi * 2) / numPoints
	local angle = dAngle * 1.5
	local startAngle = angle
	local bigR = 0.75
	local littleR = innerRadius
	local smallAngleStep = dAngle
	local bigAngleStep = dAngle

	if (not self.taperedCogs) then
		bigAngleStep = dAngle * 2
		--local d1 = littleR * math.sin(dAngle)
		local d2 = bigR * math.sin(dAngle)
		local l = littleR * math.cos(dAngle)
		smallAngleStep = math.atan(d2, l) - bigAngleStep / 2
		angle = bigAngleStep / 2 + smallAngleStep
	end
	startAngle = angle

	mesh:SelectNone()

	for i = 1, numCogs do
		if (not self.taperedCogs) then
			angle = startAngle - (i - 1) * bigAngleStep * 2
		end
		v.x = littleR * math.sin(angle)
		v.y = littleR * math.cos(angle)
		if (i == 1) then
			mesh:AddLonePoint(v, 0)
		else
			mesh:AppendPoint(v, 0)
		end
		angle = angle - smallAngleStep

		v.x = bigR * math.sin(angle)
		v.y = bigR * math.cos(angle)
		mesh:AppendPoint(v, 0)
		angle = angle - bigAngleStep

		v.x = bigR * math.sin(angle)
		v.y = bigR * math.cos(angle)
		mesh:AppendPoint(v, 0)
		angle = angle - smallAngleStep

		v.x = littleR * math.sin(angle)
		v.y = littleR * math.cos(angle)
		mesh:AppendPoint(v, 0)
		angle = angle - bigAngleStep
	end

	v.x = littleR * math.sin(angle)
	v.y = littleR * math.cos(angle)
	mesh:AppendPoint(v, 0)

	mesh:WeldPoints(oldNumPoints + numPoints, oldNumPoints, 0)

	for i = 0, numPoints - 1 do
		mesh:Point(oldNumPoints + i):SetCurvature(MOHO.PEAKED, 0)
	end

	mesh:SelectConnected()
end
