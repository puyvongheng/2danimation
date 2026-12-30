-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_SimplifyCurve"

-- **************************************************
-- General information about this script
-- **************************************************

LM_SimplifyCurve = {}

LM_SimplifyCurve.BASE_STR = 2770

function LM_SimplifyCurve:Name()
	return "Simplify Curve"
end

function LM_SimplifyCurve:Version()
	return "8.0"
end

function LM_SimplifyCurve:Description()
	return MOHO.Localize("/Scripts/Menu/SimplifyCurve/Description=Simplifies selected curve(s) by removing points.")
end

function LM_SimplifyCurve:Creator()
	return "Lost Marble LLC"
end

function LM_SimplifyCurve:UILabel()
	return(MOHO.Localize("/Scripts/Menu/SimplifyCurve/SimplifyCurve=Simplify Curve"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_SimplifyCurve.simplifyAngle = 15.0

-- **************************************************
-- Simplify Curve dialog
-- **************************************************

local LM_SimplifyCurveDialog = {}

function LM_SimplifyCurveDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/SimplifyCurve/Title=Simplify Curve"), LM_SimplifyCurveDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/SimplifyCurve/Note1=Simplify selected curves:")), LM.GUI.ALIGN_CENTER)
	l:PushH(LM.GUI.ALIGN_CENTER)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/SimplifyCurve/ToleranceAngle=Tolerance angle")))
		d.simplifyAngle = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
		l:AddChild(d.simplifyAngle)
	l:Pop()

	return d
end

function LM_SimplifyCurveDialog:UpdateWidgets()
	self.simplifyAngle:SetValue(LM_SimplifyCurve.simplifyAngle)
end

function LM_SimplifyCurveDialog:OnValidate()
	local b = true
	if (not self:Validate(self.simplifyAngle, 1, 60)) then
		b = false
	end
	return b
end

function LM_SimplifyCurveDialog:OnOK()
	LM_SimplifyCurve.simplifyAngle = self.simplifyAngle:IntValue()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_SimplifyCurve:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end

function LM_SimplifyCurve:Run(moho)
--	local dlog = LM_SimplifyCurveDialog:new(moho)
--	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
--		return
--	end

	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	for curveID = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(curveID)
		if (curve:IsPartiallySelected()) then
			--mesh:SimplifyCurve(curveID, math.rad(self.simplifyAngle))
			mesh:AdvancedCurveSimplification(curveID, moho.drawingFrame, 0.0, 0.0001, 0.01)
		end
	end
end
