-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ZigZag"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ZigZag = {}

LM_ZigZag.BASE_STR = 2460

function LM_ZigZag:Name()
	return "Zig Zag"
end

function LM_ZigZag:Version()
	return "6.0"
end

function LM_ZigZag:Description()
	return MOHO.Localize("/Scripts/Menu/ZigZag/Description=Draws zig-zag style shading between two selected curves.")
end

function LM_ZigZag:Creator()
	return "Lost Marble LLC"
end

function LM_ZigZag:UILabel()
	return(MOHO.Localize("/Scripts/Menu/ZigZag/ZigZag=Zig Zag..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ZigZag.spikeCount = 10
LM_ZigZag.backwards = false
LM_ZigZag.curviness = 0.0
LM_ZigZag.randomness = 0.0

-- **************************************************
-- Split Curve dialog
-- **************************************************

local LM_ZigZagDialog = {}

function LM_ZigZagDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/ZigZag/Title=Zig Zag"), LM_ZigZagDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/ZigZag/Note1=Create zig-zag shading between two selected curves")), LM.GUI.ALIGN_CENTER)
	l:PushH(LM.GUI.ALIGN_CENTER)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/ZigZag/SpikeCount=Spike count")))
		d.spikeCount = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
		l:AddChild(d.spikeCount)
	l:Pop()
	d.backwards = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/ZigZag/Reverse=Reverse"))
	l:AddChild(d.backwards)
	l:PushH(LM.GUI.ALIGN_CENTER)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/ZigZag/Curviness=Curviness (-1 to 1)")))
		d.curviness = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_FLOAT)
		l:AddChild(d.curviness)
	l:Pop()
	l:PushH(LM.GUI.ALIGN_CENTER)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/ZigZag/Randomness=Randomness (0 to 1)")))
		d.randomness = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UFLOAT)
		l:AddChild(d.randomness)
	l:Pop()

	return d
end

function LM_ZigZagDialog:UpdateWidgets()
	self.spikeCount:SetValue(LM_ZigZag.spikeCount)
	self.backwards:SetValue(LM_ZigZag.backwards)
	self.curviness:SetValue(LM_ZigZag.curviness)
	self.randomness:SetValue(LM_ZigZag.randomness)
end

function LM_ZigZagDialog:OnValidate()
	local b = true
	if (not self:Validate(self.spikeCount, 1, 1000)) then
		b = false
	end
	if (not self:Validate(self.curviness, -5.0, 5.0)) then
		b = false
	end
	if (not self:Validate(self.randomness, 0.0, 1.0)) then
		b = false
	end
	return b
end

function LM_ZigZagDialog:OnOK()
	LM_ZigZag.spikeCount = self.spikeCount:IntValue()
	LM_ZigZag.backwards = self.backwards:Value()
	LM_ZigZag.curviness = self.curviness:FloatValue()
	LM_ZigZag.randomness = self.randomness:FloatValue()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ZigZag:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end

function LM_ZigZag:Run(moho)
	local dlog = LM_ZigZagDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	if (moho:CountSelectedCurves() ~= 2) then
		return false
	end

	local curve1 = nil
	local curve2 = nil

	-- find two selected curves
	for curveID = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(curveID)
		if (curve:IsSelected()) then
			if (curve1 == nil) then
				curve1 = curve
			elseif (curve2 == nil) then
				curve2 = curve
			end
		end
	end

	-- make sure we have two selected curves
	if (curve1 == nil or curve2 == nil) then
		return
	end

	if (self.backwards) then -- swap the two curves
		local curve = curve1
		curve1 = curve2
		curve2 = curve
	end

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()
	
	local startPt = mesh:CountPoints()
	local inc = 1.0 / self.spikeCount
	local randMag = inc * self.randomness
	local f1 = 0.0
	local f2 = inc / 2.0
	local curvy = false

	if (math.abs(self.curviness) > 0.0001) then
		curvy = true
	end

	local v1 = curve1:GetPercentLocation(0.0)
	mesh:AddLonePoint(v1, 0)
	f1 = f1 + inc
	
	while (f1 < 1.0 + inc / 2.0) do
		local fv1 = f1 + MOHO.RandomRange(-randMag, randMag)
		local nextV1 = curve1:GetPercentLocation(fv1)
		if (f1 > 1.0 - inc / 2) then
			nextV1 = curve1:GetPercentLocation(1.0)
		else
			local v3 = curve2:GetPercentLocation(fv1)
			nextV1 = (nextV1 * 3 + v3) / 4.0
		end

		local v2 = curve2:GetPercentLocation(f2 + MOHO.RandomRange(-randMag, randMag))
		if (curvy) then
			local tangent = curve1:GetPercentTangent((f1 + f2) / 2.0):Norm()
			tangent = tangent + curve2:GetPercentTangent((f1 + f2) / 2.0):Norm()
			tangent:NormMe()
			tangent = tangent * (nextV1 - v1):Mag()
			mesh:AppendPoint((v1 + v2) / 2.0 + tangent * self.curviness, 0)
			mesh:Point(mesh:CountPoints() - 1):SetCurvature(2.0 / 3.0, 0)
		end
		mesh:AppendPoint(v2, 0)
		mesh:Point(mesh:CountPoints() - 1):SetCurvature(MOHO.PEAKED, 0)
		
		if (curvy) then
			local tangent = curve1:GetPercentTangent((f1 + f2) / 2.0):Norm()
			tangent = tangent + curve2:GetPercentTangent((f1 + f2) / 2.0):Norm()
			tangent:NormMe()
			tangent = tangent * (nextV1 - v1):Mag()
			mesh:AppendPoint((nextV1 + v2) / 2.0 + tangent * self.curviness, 0)
			mesh:Point(mesh:CountPoints() - 1):SetCurvature(2.0 / 3.0, 0)
		end
		v1 = nextV1
		mesh:AppendPoint(v1, 0)
		mesh:Point(mesh:CountPoints() - 1):SetCurvature(MOHO.PEAKED, 0)
		
		f2 = f2 + inc
		f1 = f1 + inc
	end
	mesh:Point(startPt):SetCurvature(MOHO.PEAKED, 0)

	-- mark the ends of the base curve and the ends of the spikes for the welding to come later
	local cpt1 = curve1:Point(0)
	local cpt2 = curve1:Point(curve1:CountPoints() - 1)
	local spt1 = mesh:Point(startPt)
	local spt2 = mesh:Point(mesh:CountPoints() - 1)

	-- add midpoint curves to allow for curvy spikes
--	local midStartPt = mesh:CountPoints()
--	local curve = mesh:Curve(mesh:CountCurves() - 1)
--	for segID = curve:CountSegments() - 1, 0, -1 do
--		local pt1 = curve:Point(segID)
--		local pt2 = curve:Point(segID + 1)
--		mesh:AddPoint((pt1.fPos + pt2.fPos) / 2.0, mesh:CountCurves() - 1, segID, 0)
--	end
--	for pointID = midStartPt, mesh:CountPoints() - 1 do
--		mesh:Point(pointID):SetCurvature(2.0 / 3.0, 0)
--	end

	-- weld the spikes to the base source curve
	mesh:WeldPoints(mesh:PointID(cpt1), mesh:PointID(spt1), 0)
	mesh:WeldPoints(mesh:PointID(cpt2), mesh:PointID(spt2), 0)
	
	-- fill the spiky area
	mesh:SelectNone()
	mesh:Point(mesh:CountPoints() - 1).fSelected = true
	mesh:SelectConnected()
	local shapeID = moho:CreateShape(true, false, 0)
	if (shapeID >= 0) then
		mesh:Shape(shapeID).fHasOutline = false
	end
end
