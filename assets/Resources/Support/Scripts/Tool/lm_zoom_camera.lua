-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ZoomCamera"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ZoomCamera = {}

LM_ZoomCamera.BASE_STR = 2380

function LM_ZoomCamera:Name()
	return "Zoom Camera"
end

function LM_ZoomCamera:Version()
	return "6.0"
end

function LM_ZoomCamera:Description()
	return MOHO.Localize("/Scripts/Tool/ZoomCamera/Description=Zoom the camera in and out")
end

function LM_ZoomCamera:Creator()
	return "Lost Marble LLC"
end

function LM_ZoomCamera:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ZoomCamera/ZoomCamera=Zoom Camera"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ZoomCamera.startVal = 0

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ZoomCamera:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- when editing an action, disable camera edits
	end
	return true
end

function LM_ZoomCamera:OnMouseDown(moho, mouseEvent)
	moho.document:PrepUndo(moho.layer, true)
	moho.document:SetDirty()

	self.startVal = moho.document.fCameraZoom.value
	moho.document.fCameraZoom:AddKey(moho.frame)

	mouseEvent.view:DrawMe()
end

function LM_ZoomCamera:OnMouseMoved(moho, mouseEvent)
	local zoomX = 0
	local zoomY = 0
	local defaultFov = math.rad(60)
	local minFov = math.rad(0.25)
	local maxFov = math.rad(160)

	zoomX = self.startVal
	zoomY = self.startVal

	if (mouseEvent.pt.x > mouseEvent.startPt.x) then
		zoomX = zoomX * (1 + 3 *
			(mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width())
	else
		zoomX = zoomX * (1 + 1.5 *
			(mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width())
	end

	if (mouseEvent.pt.y > mouseEvent.startPt.y) then
		zoomY = zoomY * (1 + 3 *
			(mouseEvent.pt.y - mouseEvent.startPt.y) / mouseEvent.view:Graphics():Height())
	else
		zoomY = zoomY * (1 + 1.5 *
			(mouseEvent.pt.y - mouseEvent.startPt.y) / mouseEvent.view:Graphics():Height())
	end

	zoomX = (zoomX + zoomY) * 0.5
	if (zoomX < 0.01) then
		zoomX = 0.01
	end

	zoomX = defaultFov / zoomX
	if (zoomX < minFov) then
		zoomX = minFov
	end
	if (zoomX > maxFov) then
		zoomX = maxFov
	end
	zoomX = defaultFov / zoomX

	moho.document.fCameraZoom:SetValue(moho.frame, zoomX)
	moho.document:DepthSort()

	mouseEvent.view:DrawMe()
end

function LM_ZoomCamera:OnMouseUp(moho, mouseEvent)
	moho:NewKeyframe(CHANNEL_CAMERA_ZOOM)
end

function LM_ZoomCamera:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TrackCamera:OnInputDeviceEvent(moho, deviceEvent)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_ZoomCamera.CHANGE_FOV = MOHO.MSG_BASE
LM_ZoomCamera.CHANGE_MM = MOHO.MSG_BASE + 1
LM_ZoomCamera.RESET = MOHO.MSG_BASE + 2
LM_ZoomCamera.DEFAULT_FOV = math.rad(60)

function LM_ZoomCamera:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ZoomCamera/VerticalFieldOfView=Vertical field of view (degrees):")))
	self.zoomFov = LM.GUI.TextControl(0, "00.0000", self.CHANGE_FOV, LM.GUI.FIELD_UFLOAT)
	self.zoomFov:SetUnits(LM.GUI.UNIT_DEGREES)
	self.zoomFov:SetWheelInc(5)
	layout:AddChild(self.zoomFov)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ZoomCamera/FocalLength=Focal length (35mm equiv):")))
	self.focalLength = LM.GUI.TextControl(0, "00.0000", self.CHANGE_MM, LM.GUI.FIELD_UFLOAT)
	self.focalLength:SetWheelInc(1)
	layout:AddChild(self.focalLength)

	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ZoomCamera/Reset=Reset"), self.RESET))
end

function LM_ZoomCamera:UpdateWidgets(moho)
	local camFov = self.DEFAULT_FOV / moho.document.fCameraZoom.value
	self.zoomFov:SetValue(math.deg(camFov))

--[[
horizontal field of view = 2 atan(0.5 width / focallength)
vertical field of view = 2 atan(0.5 height / focallength)
35mm film has dimensions 36mm wide x 24mm high
]]
	local focalLength = 12.0 / math.tan(camFov / 2.0)
	self.focalLength:SetValue(focalLength)
end

function LM_ZoomCamera:HandleMessage(moho, view, msg)
	local newVal = 0

	if (msg == self.RESET) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		if (moho.frame == 0) then
			newVal = 2
			moho.document.fCameraZoom:SetValue(0, newVal)
		else
			newVal = moho.document.fCameraZoom:GetValue(0)
			moho.document.fCameraZoom:SetValue(moho.frame, newVal)
		end
		self:UpdateWidgets(moho)
		moho:NewKeyframe(CHANNEL_CAMERA_ZOOM)
	elseif (msg == self.CHANGE_FOV) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		newVal = self.zoomFov:FloatValue()
		if (newVal < 0.25 or newVal > 160) then
			newVal = LM.Clamp(newVal, 0.25, 160)
			self.zoomFov:SetValue(newVal)
		end

		local focalLength = 12.0 / math.tan(math.rad(newVal) / 2.0)
		self.focalLength:SetValue(focalLength)

		newVal = self.DEFAULT_FOV / math.rad(newVal)
		local d = moho.document.fCameraZoom:GetValue(moho.frame) - newVal
		if (math.abs(d) > 0.0001) then
			moho.document.fCameraZoom:SetValue(moho.frame, newVal)
			moho:NewKeyframe(CHANNEL_CAMERA_ZOOM)
		end
	elseif (msg == self.CHANGE_MM) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		newVal = self.focalLength:FloatValue()
		if (newVal < 1) then
			newVal = 1
		end
		newVal = math.deg(2.0 * math.atan(12.0 / newVal))
		if (newVal < 0.25 or newVal > 160) then
			newVal = LM.Clamp(newVal, 0.25, 160)
			local focalLength = 12.0 / math.tan(math.rad(newVal) / 2.0)
			self.focalLength:SetValue(focalLength)
		end
		self.zoomFov:SetValue(newVal)

		newVal = self.DEFAULT_FOV / math.rad(newVal)
		local d = moho.document.fCameraZoom:GetValue(moho.frame) - newVal
		if (math.abs(d) > 0.0001) then
			moho.document.fCameraZoom:SetValue(moho.frame, newVal)
			moho:NewKeyframe(CHANNEL_CAMERA_ZOOM)
		end
	end
end
