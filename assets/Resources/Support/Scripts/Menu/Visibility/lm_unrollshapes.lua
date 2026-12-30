-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_UnrollShapes"

-- **************************************************
-- General information about this script
-- **************************************************

LM_UnrollShapes = {}

LM_UnrollShapes.BASE_STR = 2550

function LM_UnrollShapes:Name()
	return "Unroll Shapes"
end

function LM_UnrollShapes:Version()
	return "10.0"
end

function LM_UnrollShapes:Description()
	return MOHO.Localize("/Scripts/Menu/UnrollShapes/Description=Unroll the vector shapes in the selected layer.")
end

function LM_UnrollShapes:Creator()
	return "Lost Marble LLC"
end

function LM_UnrollShapes:UILabel()
	return(MOHO.Localize("/Scripts/Menu/UnrollShapes/UnrollShapes=Unroll Shapes..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_UnrollShapes.duration = 4
LM_UnrollShapes.reverse = false
LM_UnrollShapes.originMode = 0 -- 0:cascade, 1:individual centers, 2:layer origin

-- **************************************************
-- Unroll dialog
-- **************************************************

local LM_UnrollShapesDialog = {}

function LM_UnrollShapesDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/UnrollShapes/Title=Unroll Shapes"), LM_UnrollShapesDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/UnrollShapes/ShapeTransition=Shape transition")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.duration = LM.GUI.TextControl(0, "00.0000", 0, LM.GUI.FIELD_UINT)
			d.duration:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.duration)
		l:Pop()
	l:Pop()

	l:PushV()
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/UnrollShapes/ShowHide=Show / Hide")), LM.GUI.ALIGN_LEFT)
		l:Indent()
		d.showShapes = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/UnrollShapes/ShowShapes=Show shapes"))
		l:AddChild(d.showShapes, LM.GUI.ALIGN_LEFT)
		d.hideShapes = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/UnrollShapes/HideShape=Hide shapes"))
		l:AddChild(d.hideShapes, LM.GUI.ALIGN_LEFT)
		l:Unindent()
	l:Pop()

	l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)

	l:PushV()
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/UnrollShapes/ShapeOrigin=Shape Origin")), LM.GUI.ALIGN_LEFT)
		l:Indent()
		d.cascade = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/UnrollShapes/Cascade=Cascade"))
		l:AddChild(d.cascade, LM.GUI.ALIGN_LEFT)
		d.individualCenters = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/UnrollShapes/IndividualCenters=Individual centers"))
		l:AddChild(d.individualCenters, LM.GUI.ALIGN_LEFT)
		d.layerOrigin = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/UnrollShapes/LayerOrigin=Layer origin"))
		l:AddChild(d.layerOrigin, LM.GUI.ALIGN_LEFT)
		l:Unindent()
	l:Pop()

	return d
end

function LM_UnrollShapesDialog:UpdateWidgets()
	self.duration:SetValue(LM_UnrollShapes.duration)
	self.showShapes:SetValue(not LM_UnrollShapes.reverse)
	self.hideShapes:SetValue(LM_UnrollShapes.reverse)
	self.cascade:SetValue(LM_UnrollShapes.originMode == 0)
	self.individualCenters:SetValue(LM_UnrollShapes.originMode == 1)
	self.layerOrigin:SetValue(LM_UnrollShapes.originMode == 2)
end

function LM_UnrollShapesDialog:OnValidate()
	local b = true
	if (not self:Validate(self.duration, 1, 1000000)) then
		b = false
	end
	return b
end

function LM_UnrollShapesDialog:OnOK()
	LM_UnrollShapes.duration = self.duration:IntValue()
	LM_UnrollShapes.reverse = self.hideShapes:Value()
	if (self.individualCenters:Value()) then
		LM_UnrollShapes.originMode = 1
	elseif (self.layerOrigin:Value()) then
		LM_UnrollShapes.originMode = 2
	else
		LM_UnrollShapes.originMode = 0
	end
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_UnrollShapes:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	return true
end

function LM_UnrollShapes:Run(moho)
	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end
	if (mesh:CountShapes() < 1) then
		return
	end

	local dlog = LM_UnrollShapesDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:SetDirty()
	moho.document:PrepUndo(moho.layer)

	local origin = LM.Vector2:new_local()
	local shapeOrigin = LM.Vector2:new_local()
	local minV = LM.Vector2:new_local()
	local maxV = LM.Vector2:new_local()
	local startFrame = moho.layerFrame
	local curveID = -1
	local segID = -1
	local pointsProcessed = {}
	local frameInc = self.duration / 4
	if (frameInc < 1) then
		frameInc = 1
	end

	origin = mesh:Shape(0):ShapeCenter()
	if (self.originMode == 2) then
		origin = moho.layer:Origin()
		shapeOrigin:Set(origin)
	end

	local startID = 0
	local endID = mesh:CountShapes() - 1
	local incID = 1
	if (self.reverse) then
		startID = mesh:CountShapes() - 1
		endID = 0
		incID = -1
	end

	for shapeID = startID, endID, incID do
		local shape = mesh:Shape(shapeID)
		shape:ShapeBounds(minV, maxV)
		if (self.originMode == 0) then
			if (shapeID == 0) then
				origin = shape:ShapeCenter()
				shapeOrigin:Set(origin)
			else
				shapeOrigin:Set(origin)
				if (shapeOrigin.x < minV.x) then
					shapeOrigin.x = minV.x
				end
				if (shapeOrigin.y < minV.y) then
					shapeOrigin.y = minV.y
				end
				if (shapeOrigin.x > maxV.x) then
					shapeOrigin.x = maxV.x
				end
				if (shapeOrigin.y > maxV.y) then
					shapeOrigin.y = maxV.y
				end
			end
		elseif (self.originMode == 1) then
			origin = shape:ShapeCenter()
			shapeOrigin:Set(origin)
		elseif (self.originMode == 2) then
			shapeOrigin:Set(origin)
		end
		
		for edgeID = 0, shape:CountEdges() - 1 do
			curveID, segID = shape:GetEdge(edgeID, curveID, segID)
			if (curveID >= 0 and segID >= 0) then
				for i = 0, 1 do
					local curve = mesh:Curve(curveID)
					local curvePtID = segID
					if (i == 1) then
						curvePtID = (curvePtID + 1) % curve:CountPoints()
					end
					local point = curve:Point(curvePtID)
					local pointID = mesh:PointID(point)
					if (not pointsProcessed[pointID]) then
						pointsProcessed[pointID] = true
						if (self.reverse) then
							point.fAnimPos:SetValue(moho.layerFrame, point.fAnimPos.value)
							point.fAnimPos:SetValue(startFrame, point.fAnimPos.value)
							point.fAnimPos:SetValue(startFrame + self.duration, shapeOrigin)
						else
							point.fAnimPos:SetValue(startFrame + self.duration, point.fAnimPos.value)
							point.fAnimPos:SetValue(moho.layerFrame, shapeOrigin)
							point.fAnimPos:SetValue(startFrame, shapeOrigin)
							if (moho.frame > 0) then
								local prevKey = point.fAnimPos:GetClosestKeyID(moho.frame - 1)
								if (prevKey >= 0) then
									point.fAnimPos:SetValue(point.fAnimPos:GetKeyWhen(prevKey), shapeOrigin)
								end
							end
						end
					end
				end
			end
		end
		
		startFrame = startFrame + frameInc
	end
end
