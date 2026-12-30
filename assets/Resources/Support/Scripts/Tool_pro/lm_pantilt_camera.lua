-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_PanTiltCamera"

-- **************************************************
-- General information about this script
-- **************************************************

LM_PanTiltCamera = {}

LM_PanTiltCamera.BASE_STR = 2170

function LM_PanTiltCamera:Name()
	return "Pan/Tilt Camera"
end

function LM_PanTiltCamera:Version()
	return "6.0"
end

function LM_PanTiltCamera:Description()
	return MOHO.Localize("/Scripts/Tool/PanTiltCamera/Description=Pan (rotate) the camera side to side, and up and down (hold <shift> to constrain, <alt> to orbit the center point)")
end

function LM_PanTiltCamera:Creator()
	return "Lost Marble LLC"
end

function LM_PanTiltCamera:UILabel()
	return(MOHO.Localize("/Scripts/Tool/PanTiltCamera/PanTiltCamera=Pan/Tilt Camera"))
end

function LM_PanTiltCamera:LoadPrefs(prefs)
	self.orbitRadius = prefs:GetFloat("LM_PanTiltCamera.orbitRadius", 3.7320508)
end

function LM_PanTiltCamera:SavePrefs(prefs)
	prefs:SetFloat("LM_PanTiltCamera.orbitRadius", self.orbitRadius)
end

function LM_PanTiltCamera:ResetPrefs()
	self.orbitRadius = 3.7320508
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_PanTiltCamera.startVal = LM.Vector2:new_local()
LM_PanTiltCamera.startPos = LM.Vector3:new_local()
LM_PanTiltCamera.orbitMode = false
LM_PanTiltCamera.orbitRadius = 3.7320508

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_PanTiltCamera:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- when editing an action, disable camera edits
	end
	return true
end

function LM_PanTiltCamera:OnMouseDown(moho, mouseEvent)
	if (mouseEvent.altKey) then
		self.orbitMode = true
	else
		self.orbitMode = false
	end

	moho.document:PrepUndo(moho.layer, true)
	moho.document:SetDirty()

	self.startVal:Set(moho.document.fCameraPanTilt.value)
	moho.document.fCameraPanTilt:AddKey(moho.frame)
	if (self.orbitMode) then
		self.startPos:Set(moho.document.fCameraTrack.value)
		moho.document.fCameraTrack:AddKey(moho.frame)
	end

	mouseEvent.view:DrawMe()
end

function LM_PanTiltCamera:OnMouseMoved(moho, mouseEvent)
	local v = LM.Vector2:new_local()

	v:Set(self.startVal)

	if (self.orbitMode) then
		v.x = v.x - (math.pi / 2) * (mouseEvent.pt.y - mouseEvent.startPt.y) / mouseEvent.view:Graphics():Height()
		v.y = v.y - math.pi * (mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width()
	else
		v.x = v.x + (math.pi / 2) * (mouseEvent.pt.y - mouseEvent.startPt.y) / mouseEvent.view:Graphics():Height()
		v.y = v.y + math.pi * (mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width()
	end

	v.x = LM.Clamp(v.x, -math.pi / 2, math.pi / 2)

	if (mouseEvent.shiftKey) then
		local dx = math.abs(mouseEvent.pt.x - mouseEvent.startPt.x)
		local dy = math.abs(mouseEvent.pt.y - mouseEvent.startPt.y)
		if (dx > dy * 3) then
			v.x = self.startVal.x
		else
			v.y = self.startVal.y
		end
	end

	if (self.orbitMode) then
		local centerPoint = LM.Vector3:new_local()
		centerPoint:Set(0, 0, -self.orbitRadius)
		centerPoint:Rotate(LM.X_AXIS, self.startVal.x)
		centerPoint:Rotate(LM.Y_AXIS, self.startVal.y)
		centerPoint = centerPoint + self.startPos

		local v3 = LM.Vector3:new_local()
		v3:Set(0, 0, self.orbitRadius)
		v3:Rotate(LM.X_AXIS, v.x)
		v3:Rotate(LM.Y_AXIS, v.y)
		moho.document.fCameraTrack:SetValue(moho.frame, v3 + centerPoint)
	end

	moho.document.fCameraPanTilt:SetValue(moho.frame, v)
	moho.document:DepthSort()

	mouseEvent.view:DrawMe()
end

function LM_PanTiltCamera:OnMouseUp(moho, mouseEvent)
	moho:NewKeyframe(CHANNEL_CAMERA_PANTILT)
	if (self.orbitMode) then
		moho:NewKeyframe(CHANNEL_CAMERA_TRACK)

--[[
		Here's the problem with orbit mode.

		The pitch and yaw angles of the camera can interpolate normally. However, the position
		of the camera should really not interpolate from point to point. The worst case would be
		if the camera rotated from the front to the back of an object. The camera positon would
		then interpolate *through* the object. The correct behavior would be for the camera position
		to move along the outside surface of a virtual sphere, keeping a constant radius from
		the center of attention. But the application just sees all these as keyframes, and can't
		know the user's intent.

		One solution would be to add a bunch of intermediate keyframes that move along the
		virtual sphere. The problem with this is that if the user then orbits to a different
		angle at the same frame, all those intermediate keys become junk.

		Maybe I could tag those intermediate keys, and then automatically delete them
		(and create new ones) if the user changes the orbit.
]]
		if (moho.frame > 0) then
			local interp = MOHO.InterpSetting:new_local()
			-- find the preview camera track keyframe
			local prevFrame = moho.frame - 1
			while (prevFrame >= 0) do
				if (moho.document.fCameraPanTilt:HasKey(prevFrame)) then
					break
				end
				if (moho.document.fCameraTrack:HasKey(prevFrame)) then
					moho.document.fCameraTrack:GetKeyInterp(prevFrame, interp)
					if (not (interp.tags == 2)) then
						break
					end
				end
				prevFrame = prevFrame - 1
			end

			if (prevFrame >= 0 and moho.frame > prevFrame + 1) then -- only add keys if there is space between previous and now
				-- mark the previous pan/tilt keyframe for linear interpolation
				local keyID = moho.document.fCameraPanTilt:GetClosestKeyID(moho.frame)
				if (keyID > 0) then
					moho.document.fCameraPanTilt:GetKeyInterpByID(keyID - 1, interp)
					interp.interpMode = MOHO.INTERP_LINEAR
					moho.document.fCameraPanTilt:SetKeyInterpByID(keyID - 1, interp)
				end
				-- add a series of specially tagged camera track keys to ensure a smooth orbit
				local interpAngle = LM.Vector2:new_local()
				local centerPoint = LM.Vector3:new_local()
				local v = LM.Vector3:new_local()
				centerPoint:Set(0, 0, -self.orbitRadius)
				centerPoint:Rotate(LM.X_AXIS, self.startVal.x)
				centerPoint:Rotate(LM.Y_AXIS, self.startVal.y)
				centerPoint = centerPoint + self.startPos
				for frame = prevFrame + 1, moho.frame - 1 do
					interpAngle = moho.document.fCameraPanTilt:GetValue(frame)

					v:Set(0, 0, self.orbitRadius)
					v:Rotate(LM.X_AXIS, interpAngle.x)
					v:Rotate(LM.Y_AXIS, interpAngle.y)
					moho.document.fCameraTrack:SetValue(frame, v + centerPoint)

					moho.document.fCameraTrack:GetKeyInterp(frame, interp)
					interp.tags = 2
					moho.document.fCameraTrack:SetKeyInterp(frame, interp)
				end
				moho:UpdateUI()
			end
		end
	end
	moho:UpdateUI()
end

function LM_PanTiltCamera:OnInputDeviceEvent(moho, deviceEvent)
	if (deviceEvent.inputData:GetString("DeviceType") == "Wacom Multitouch") then
		local mtState = deviceEvent.inputData:GetInt("MultitouchState")
		local mtMousePt = deviceEvent.inputData:GetPoint("MultitouchCenterPoint")
		if (mtState == 1) then -- first finger down
			self.mtFingersTouching = 0 -- we'll get the correct number on the next event
			self.mtTranslate = LM.Point:new_local()
			self.mtStartPt = deviceEvent.inputData:GetPoint("MultitouchCenterPoint")
			self.mtAccumTranslate = LM.Point:new_local()
			self.mtScale = 1.0
			self.mtStartScale = 1.0
			self.mtAccumScale = 1.0
			self.mtAngle = 0.0
			self.mtStartAngle = 0.0
			self.mtAccumAngle = 0.0
			
			self.orbitMode = false
		
			moho.document:SetDirty()
			moho.document:PrepUndo(moho.layer, true)
			
			self.startVal:Set(moho.document.fCameraPanTilt.value)
			moho.document.fCameraPanTilt:AddKey(moho.frame)
			self.startRoll = moho.document.fCameraRoll.value
			self.startZoom = moho.document.fCameraZoom.value
			
			self.mtTranslate:Set(0.0, 0.0)
			self.mtScale = 1.0
			self.mtAngle = 0.0
		elseif (mtState == 3) then -- last finger up
			self.mtFingersTouching = 0
			moho:NewKeyframe(CHANNEL_CAMERA_PANTILT)
			moho:UpdateUI()
		elseif (mtState == 2) then -- dragging
			local fingersTouching = deviceEvent.inputData:GetInt("FingersTouching")
			if (fingersTouching ~= self.mtFingersTouching) then
				self.mtAccumTranslate = self.mtAccumTranslate + self.mtTranslate
				self.mtAccumScale = self.mtAccumScale * self.mtScale
				self.mtAccumAngle = self.mtAccumAngle + self.mtAngle
				self.mtFingersTouching = fingersTouching
				self.mtStartPt = deviceEvent.inputData:GetPoint("MultitouchCenterPoint")
				self.mtStartAngle = deviceEvent.inputData:GetFloat("MultitouchAngle")
				self.mtStartScale = deviceEvent.inputData:GetFloat("MultitouchScale")
			end
			
			if (deviceEvent.inputData:GetBool("DoubleTouch")) then
				if (fingersTouching == 2) then
					self:HandleMessage(moho, deviceEvent.view, self.RESET)
					if (moho.frame == 0) then
						moho.document.fCameraZoom:SetValue(0, 1)
						moho.document.fCameraRoll:SetValue(0, 0)
					else
						moho.document.fCameraZoom:SetValue(moho.frame, moho.document.fCameraZoom:GetValue(0))
						moho.document.fCameraRoll:SetValue(moho.frame, moho.document.fCameraRoll:GetValue(0))
					end
					if (frame ~= moho.frame) then
						moho:SetCurFrame(moho.frame) -- force a refresh when editing a key at a different frame
					end
					moho.document:DepthSort()
				end
				return true
			end

			self.mtTranslate = mtMousePt - self.mtStartPt
			self.mtScale = 1.0
			self.mtAngle = 0.0
			if (self.mtFingersTouching > 1) then
				self.mtAngle = deviceEvent.inputData:GetFloat("MultitouchAngle") - self.mtStartAngle
				self.mtScale = deviceEvent.inputData:GetFloat("MultitouchScale") / self.mtStartScale
			end
			
			local v = LM.Vector2:new_local()
		
			v:Set(self.startVal)
		
			v.x = v.x + (math.pi / 2) * (mtMousePt.y + self.mtAccumTranslate.y - self.mtStartPt.y) / deviceEvent.view:Graphics():Height()
			v.y = v.y + math.pi * (mtMousePt.x + self.mtAccumTranslate.x - self.mtStartPt.x) / deviceEvent.view:Graphics():Width()
		
			v.x = LM.Clamp(v.x, -math.pi / 2, math.pi / 2)
			
			if (deviceEvent.shiftKey) then
				local dx = math.abs(mtMousePt.x - self.mtStartPt.x)
				local dy = math.abs(mtMousePt.y - self.mtStartPt.y)
				if (dx > dy * 3) then
					v.x = self.startVal.x
				else
					v.y = self.startVal.y
				end
			end
			
			moho.document.fCameraPanTilt:SetValue(moho.frame, v)
			if (self.mtFingersTouching > 1) then
				local defaultFov = math.rad(60)
				local minFov = math.rad(0.25)
				local maxFov = math.rad(160)
				local zoom = self.startZoom * self.mtAccumScale * self.mtScale
				zoom = defaultFov / zoom
				if (zoom < minFov) then
					zoom = minFov
				end
				if (zoom > maxFov) then
					zoom = maxFov
				end
				zoom = defaultFov / zoom
				moho.document.fCameraRoll:SetValue(moho.frame, self.startRoll + self.mtAccumAngle + self.mtAngle)
				moho.document.fCameraZoom:SetValue(moho.frame, zoom)
			end
			moho.document:DepthSort()
		end

		return true
	end

	return false
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_PanTiltCamera.CHANGE = MOHO.MSG_BASE
LM_PanTiltCamera.RESET = MOHO.MSG_BASE + 1

function LM_PanTiltCamera:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/PanTiltCamera/Pan=Pan:")))
	self.pan = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	self.pan:SetUnits(LM.GUI.UNIT_DEGREES)
	self.pan:SetWheelInc(5)
	layout:AddChild(self.pan)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/PanTiltCamera/Tilt=Tilt:")))
	self.tilt = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	self.tilt:SetUnits(LM.GUI.UNIT_DEGREES)
	self.tilt:SetWheelInc(5)
	layout:AddChild(self.tilt)

	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/PanTiltCamera/Reset=Reset"), self.RESET))

	layout:AddChild(LM.GUI.Divider(true), LM.GUI.ALIGN_FILL)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/PanTiltCamera/OrbitRadius=Orbit radius:")))
	self.orbitRadiusText = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_UFLOAT)
	self.orbitRadiusText:SetWheelInc(1)
	layout:AddChild(self.orbitRadiusText)
end

function LM_PanTiltCamera:UpdateWidgets(moho)
	self.pan:SetValue(math.deg(moho.document.fCameraPanTilt.value.y))
	self.tilt:SetValue(math.deg(moho.document.fCameraPanTilt.value.x))
	self.orbitRadiusText:SetValue(self.orbitRadius)
end

function LM_PanTiltCamera:HandleMessage(moho, view, msg)
	local newVal = LM.Vector2:new_local()

	if (msg == self.RESET) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		if (moho.frame == 0) then
			newVal:Set(0, 0)
			moho.document.fCameraPanTilt:SetValue(0, newVal)
		else
			newVal:Set(moho.document.fCameraPanTilt:GetValue(0))
			moho.document.fCameraPanTilt:SetValue(moho.frame, newVal)
		end
		self:UpdateWidgets(moho)
		moho:NewKeyframe(CHANNEL_CAMERA_PANTILT)
		moho:UpdateUI()
	elseif (msg == self.CHANGE) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		newVal.y = math.rad(self.pan:FloatValue())
		newVal.x = math.rad(self.tilt:FloatValue())
		local vec = moho.document.fCameraPanTilt:GetValue(moho.frame) - newVal
		if (vec:Mag() > 0.0001) then
			moho.document.fCameraPanTilt:SetValue(moho.frame, newVal)
			moho:NewKeyframe(CHANNEL_CAMERA_PANTILT)
			moho:UpdateUI()
		end

		self.orbitRadius = self.orbitRadiusText:FloatValue()
		if (self.orbitRadius < 0.001) then
			self.orbitRadius = 0.001
			self.orbitRadiusText:SetValue(self.orbitRadius)
		end
	end
end
