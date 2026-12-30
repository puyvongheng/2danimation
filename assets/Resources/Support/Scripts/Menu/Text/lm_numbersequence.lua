--[[
**************************************************
**************************************************

This script generates a sequence of numbers as text layers.

Programming:
Mike Clifton

**************************************************
**************************************************
]]

-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_NumberSequence"

-- **************************************************
-- General information about this script
-- **************************************************

LM_NumberSequence = {}

LM_NumberSequence.BASE_STR = 2510

function LM_NumberSequence:Name()
	return "Number Sequence"
end

function LM_NumberSequence:Version()
	return "1.0"
end

function LM_NumberSequence:Description()
	return MOHO.Localize("/Scripts/Menu/NumberSequence/Description=Creates a sequence of numbers.")
end

function LM_NumberSequence:Creator()
	return "Lost Marble LLC"
end

function LM_NumberSequence:UILabel()
	return(MOHO.Localize("/Scripts/Menu/NumberSequence/NumberSequence=Number Sequence..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_NumberSequence.frameCount = 50
LM_NumberSequence.font = ""

-- **************************************************
-- Credits dialog
-- **************************************************

local LM_NumberSequenceDialog = {}

LM_NumberSequenceDialog.UPDATE = MOHO.MSG_BASE

function LM_NumberSequenceDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/NumberSequence/Title=Number Sequence"), LM_NumberSequenceDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH()
	l:PushV()

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/NumberSequence/FrameCount=Frame count")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.frameCount = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
			d.frameCount:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.frameCount)
		l:Pop()
	l:Pop()

	d.fontPreview = MOHO.FontPreview(64, 64)
	l:AddChild(d.fontPreview, LM.GUI.ALIGN_FILL)

	l:Pop()

	l:AddPadding(16)
	d.fontList = LM.GUI.TextList(200, 64, self.UPDATE)
	l:AddChild(d.fontList, LM.GUI.ALIGN_FILL)
	moho:FillInFontList(d.fontList)

	l:Pop()

	return d
end

function LM_NumberSequenceDialog:UpdateWidgets()
	self.frameCount:SetValue(LM_NumberSequence.frameCount)
	if (not self.fontList:SetSelItem(LM_NumberSequence.font)) then
		self.fontList:SetSelItem(0)
	end
	self:HandleMessage(self.UPDATE)
end

function LM_NumberSequenceDialog:OnValidate()
	local b = true
	if (not self:Validate(self.frameCount, 1, 1000000)) then
		b = false
	end
	return b
end

function LM_NumberSequenceDialog:HandleMessage(what)
	if (what == self.UPDATE) then
		self.fontPreview:SetPreviewText(self.fontList:SelItemLabel())
		self.fontPreview:SetFontName(self.fontList:SelItemLabel())
		self.fontPreview:Refresh()
	end
end

function LM_NumberSequenceDialog:OnOK()
	LM_NumberSequence.frameCount = self.frameCount:IntValue()
	LM_NumberSequence.font = self.fontList:SelItemLabel()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_NumberSequence:Run(moho)
	local dlog = LM_NumberSequenceDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:SetDirty()
	moho.document:PrepUndo(NULL)

	MOHO.MohoGlobals.InsertText.FillCol.r = 0
	MOHO.MohoGlobals.InsertText.FillCol.g = 0
	MOHO.MohoGlobals.InsertText.FillCol.b = 0
	for i = 1, self.frameCount do
		local layer = moho:CreateNewLayer(MOHO.LT_VECTOR, false)
		layer:SetName(i)
		layer.fVisibility:SetValue(0, false)
		layer.fVisibility:SetValue(i, true)
		layer.fVisibility:SetValue(i + 1, false)
		moho:InsertText(i, self.font, true, false, true, true, 0)
	end
end
