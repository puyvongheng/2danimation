-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Tile1"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Tile1 = {}

LM_Tile1.BASE_STR = 2450

function LM_Tile1:Name()
	return "Create Tile"
end

function LM_Tile1:Version()
	return "9.5"
end

function LM_Tile1:Description()
	return MOHO.Localize("/Scripts/Menu/Tile1/Description=Creates a tile shape, ready to be edited by the user.")
end

function LM_Tile1:Creator()
	return "Lost Marble LLC"
end

function LM_Tile1:UILabel()
	return(MOHO.Localize("/Scripts/Menu/Tile1/CreateTile=Create Tile..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Tile1.tileMode = 1
LM_Tile1.radius = 0.5

-- **************************************************
-- Tile dialog
-- **************************************************

local LM_Tile1Dialog = {}

LM_Tile1Dialog.UPDATE = MOHO.MSG_BASE

function LM_Tile1Dialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/Tile1/Title=Create Tile"), LM_Tile1Dialog)
	local l = d:GetLayout()

	d.moho = moho

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/Tile1/TileShape=Tile Shape:")), LM.GUI.ALIGN_LEFT)
	l:Indent()
		d.shape1 = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/Tile1/Triangle=Triangle"), self.UPDATE)
		l:AddChild(d.shape1, LM.GUI.ALIGN_LEFT)
		d.shape2 = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/Tile1/HalfTriangle=Half triangle"), self.UPDATE)
		l:AddChild(d.shape2, LM.GUI.ALIGN_LEFT)
		d.shape3 = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/Tile1/Square=Square"), self.UPDATE)
		l:AddChild(d.shape3, LM.GUI.ALIGN_LEFT)
		d.shape4 = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/Tile1/Rectangle=Rectangle"), self.UPDATE)
		l:AddChild(d.shape4, LM.GUI.ALIGN_LEFT)
	l:Unindent()

	d.preview = MOHO.MeshPreview(200, 200)
	l:AddChild(d.preview)

	return d
end

function LM_Tile1Dialog:UpdateWidgets()
	self.shape1:SetValue(LM_Tile1.tileMode == 0)
	self.shape2:SetValue(LM_Tile1.tileMode == 1)
	self.shape3:SetValue(LM_Tile1.tileMode == 2)
	self.shape4:SetValue(LM_Tile1.tileMode == 3)
	self:UpdatePreview()
end

function LM_Tile1Dialog:OnValidate()
	local b = true
	return b
end

function LM_Tile1Dialog:HandleMessage(what)
	if (what == self.UPDATE) then
		self:UpdatePreview()
	end
end

function LM_Tile1Dialog:OnOK()
	if (self.shape1:Value()) then
		LM_Tile1.tileMode = 0
	elseif (self.shape2:Value()) then
		LM_Tile1.tileMode = 1
	elseif (self.shape3:Value()) then
		LM_Tile1.tileMode = 2
	elseif (self.shape4:Value()) then
		LM_Tile1.tileMode = 3
	end
end

function LM_Tile1Dialog:UpdatePreview()
	local mesh = self.preview:Mesh()
	mesh:Clear()

	local tileMode = 0
	if (self.shape1:Value()) then
		tileMode = 0
	elseif (self.shape2:Value()) then
		tileMode = 1
	elseif (self.shape3:Value()) then
		tileMode = 2
	elseif (self.shape4:Value()) then
		tileMode = 3
	end

	LM_Tile1:BuildPolygon(mesh, tileMode)
	self.preview:CreateShape(true)
	self.preview:Refresh()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Tile1:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end

function LM_Tile1:Run(moho)
	local dlog = LM_Tile1Dialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:SetDirty()
	moho.document:PrepUndo(nil)

	local group = moho:LayerAsGroup(moho:CreateNewLayer(MOHO.LT_GROUP, false))
	group:SetName(MOHO.Localize("/Scripts/Menu/Tile1/GroupName=Tile"))
	group:SetGroupMask(2)
	group:Metadata():Set("lm_tile_mode", self.tileMode)
	group:Metadata():Set("lm_tile_radius", self.radius)

	local layer = moho:CreateNewLayer(MOHO.LT_VECTOR, false)
	layer:SetName(MOHO.Localize("/Scripts/Menu/Tile1/MaskName=Mask"))
	moho:PlaceLayerInGroup(layer, group, true, false)
	layer:SetMaskingMode(MOHO.MM_ADD_MASK)
	layer:SetScaleCompensation(false)

	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	self:BuildPolygon(mesh, self.tileMode)
	local shapeID = moho:CreateShape(true)
	if (shapeID >= 0) then
		local shape = mesh:Shape(shapeID)
		shape.fHasOutline = true
		shape.fMyStyle.fLineCol:SetValue(0, shape.fMyStyle.fFillCol:GetValue(0))
		shape.fMyStyle.fLineWidth = 1.5 / moho.document:Height()
	end

	layer = moho:CreateNewLayer(MOHO.LT_VECTOR, false)
	layer:SetName(MOHO.Localize("/Scripts/Menu/Tile1/DesignName=Design"))
	moho:PlaceLayerInGroup(layer, group, true, false)
end

function LM_Tile1:BuildPolygon(mesh, tileMode)
	local expandedRadius = self.radius-- * 1.01
	local v = LM.Vector2:new_local()

	mesh:SelectNone()

	if (tileMode == 0) then
		v:Set(0, expandedRadius)
		mesh:AddLonePoint(v, 0)

		v:Set(0, expandedRadius)
		v:Rotate(math.rad(120))
		mesh:AppendPoint(v, 0)

		v:Set(0, expandedRadius)
		v:Rotate(math.rad(240))
		mesh:AppendPoint(v, 0)

		v:Set(0, expandedRadius)
		mesh:AppendPoint(v, 0)

		mesh:WeldPoints(0, 3, 0)

		for i = 0, 2 do
			mesh:Point(i):SetCurvature(MOHO.PEAKED, 0)
		end
	elseif (tileMode == 1) then
		v:Set(0, expandedRadius)
		mesh:AddLonePoint(v, 0)

		v:Set(0, expandedRadius)
		v:Rotate(-math.rad(120))
		mesh:AppendPoint(v, 0)

		v.x = 0
		mesh:AppendPoint(v, 0)

		v:Set(0, expandedRadius)
		mesh:AppendPoint(v, 0)

		mesh:WeldPoints(0, 3, 0)

		for i = 0, 2 do
			mesh:Point(i):SetCurvature(MOHO.PEAKED, 0)
		end
	elseif (tileMode == 2) then
		v:Set(expandedRadius, expandedRadius)
		mesh:AddLonePoint(v, 0)
		v:Set(expandedRadius, -expandedRadius)
		mesh:AppendPoint(v, 0)
		v:Set(-expandedRadius, -expandedRadius)
		mesh:AppendPoint(v, 0)
		v:Set(-expandedRadius, expandedRadius)
		mesh:AppendPoint(v, 0)
		v:Set(expandedRadius, expandedRadius)
		mesh:AppendPoint(v, 0)
		
		mesh:WeldPoints(0, 4, 0)
		for i = 0, 3 do
			mesh:Point(i):SetCurvature(MOHO.PEAKED, 0)
		end
	elseif (tileMode == 3) then
		local xRadius = expandedRadius * (1 + math.sqrt(5)) / 2
		v:Set(xRadius, expandedRadius)
		mesh:AddLonePoint(v, 0)
		v:Set(xRadius, -expandedRadius)
		mesh:AppendPoint(v, 0)
		v:Set(-xRadius, -expandedRadius)
		mesh:AppendPoint(v, 0)
		v:Set(-xRadius, expandedRadius)
		mesh:AppendPoint(v, 0)
		v:Set(xRadius, expandedRadius)
		mesh:AppendPoint(v, 0)
		
		mesh:WeldPoints(0, 4, 0)
		for i = 0, 3 do
			mesh:Point(i):SetCurvature(MOHO.PEAKED, 0)
		end
	end

	mesh:SelectAll()
end
