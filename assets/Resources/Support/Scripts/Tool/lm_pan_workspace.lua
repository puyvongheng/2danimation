-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_PanW"

-- **************************************************
-- General information about this script
-- **************************************************

LM_PanW = {}

LM_PanW.BASE_STR = 2165

function LM_PanW:Name()
	return "Pan Workspace"
end

function LM_PanW:Version()
	return "6.0"
end

function LM_PanW:IsBeginnerScript()
	return true
end

function LM_PanW:Description()
	return MOHO.Localize("/Scripts/Tool/PanWorkspace/Description=Drag mouse to pan around the workspace")
end

function LM_PanW:BeginnerDescription()
	return MOHO.Localize("/Scripts/Tool/PanWorkspace/BeginnerDescription=Click and drag your mouse to pan around the workspace. You're not animating objects - only your view of them is changing. There's a shortcut: Right-click the workspace with your mouse to pan around regardless of the tool selected.")
end

function LM_PanW:BeginnerDisabledDescription()
	return MOHO.Localize("/Scripts/Tool/PanWorkspace/BeginnerDisabledDescription=")
end

function LM_PanW:Creator()
	return "Lost Marble LLC"
end

function LM_PanW:UILabel()
	return(MOHO.Localize("/Scripts/Tool/PanWorkspace/Pan=Pan"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_PanW:OnMouseDown(moho, mouseEvent)
	mouseEvent.view:PanDown(mouseEvent.pt)
end

function LM_PanW:OnMouseMoved(moho, mouseEvent)
	mouseEvent.view:PanMoved(mouseEvent.pt)
end

function LM_PanW:OnMouseUp(moho, mouseEvent)
	mouseEvent.view:PanUp(mouseEvent.pt)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_PanW.RESET = MOHO.MSG_BASE

function LM_PanW:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/PanWorkspace/ResetView=Reset View"), self.RESET))
end

function LM_PanW:HandleMessage(moho, view, msg)
	if (msg == self.RESET) then
		view:ResetView()
	end
end
