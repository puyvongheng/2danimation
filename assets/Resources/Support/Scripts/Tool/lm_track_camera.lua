-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_TrackCamera"

-- **************************************************
-- General information about this script
-- **************************************************

LM_TrackCamera = {}

LM_TrackCamera.BASE_STR = 2360

function LM_TrackCamera:Name()
	return "Track Camera"
end

function LM_TrackCamera:Version()
	return "6.0"
end

function LM_TrackCamera:Description()
	return MOHO.Localize("/Scripts/Tool/TrackCamera/Description=Track camera side to side, and up and down (hold <shift> to constrain, <alt> to move forward and back)")
end

function LM_TrackCamera:Creator()
	return "Lost Marble LLC"
end

function LM_TrackCamera:UILabel()
	return(MOHO.Localize("/Scripts/Tool/TrackCamera/TrackCamera=Track Camera"))
end

function LM_TrackCamera:ResetPrefs()
	self.displayOn = false
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_TrackCamera.startVal = LM.Vector3:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_TrackCamera:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- when editing an action, disable camera edits
	end
	return true
end

function LM_TrackCamera:OnMouseDown(moho, mouseEvent)
	moho.document:PrepUndo(moho.layer, true)
	moho.document:SetDirty()

	self.startVal:Set(moho.document.fCameraTrack.value)
	moho.document.fCameraTrack:AddKey(moho.frame)

	mouseEvent.view:DrawMe()
end

function LM_TrackCamera:OnMouseMoved(moho, mouseEvent)
	local v1 = LM.Vector2:new_local()
	local v2 = LM.Vector2:new_local()
	local vec = LM.Vector3:new_local()
	local u1 = LM.Vector3:new_local()
	local u2 = LM.Vector3:new_local()
	local m = LM.Matrix:new_local()

	mouseEvent.view:Graphics():ScreenToWorld(mouseEvent.startPt, v1)
	mouseEvent.view:Graphics():ScreenToWorld(mouseEvent.pt, v2)

	vec:Set(self.startVal)

	u1:Set(v1.x, v1.y, 0)
	u2:Set(v2.x, v2.y, 0)
	if (mouseEvent.altKey) then
		u1:Set(0, 0, 0)
		u2:Set(0, 0, 2 * (mouseEvent.pt.y - mouseEvent.startPt.y) / mouseEvent.view:Graphics():Height())
	elseif (mouseEvent.shiftKey) then
		local pt = LM.Point:new_local()

		pt:Set(mouseEvent.pt)
		local dx = math.abs(mouseEvent.pt.x - mouseEvent.startPt.x)
		local dy = math.abs(mouseEvent.pt.y - mouseEvent.startPt.y)
		if (dx > dy * 3) then
			pt.y = mouseEvent.startPt.y
		else
			pt.x = mouseEvent.startPt.x
		end
		mouseEvent.view:Graphics():ScreenToWorld(pt, v2)
		u2:Set(v2.x, v2.y, 0)
	end

	m:Identity()
	m:Rotate(LM.Z_AXIS, moho.document.fCameraRoll.value)
	m:Rotate(LM.X_AXIS, -moho.document.fCameraPanTilt.value.x)
	m:Rotate(LM.Y_AXIS, -moho.document.fCameraPanTilt.value.y)
	m:Invert()
	m:Transform(u1)
	m:Transform(u2)

	u2 = u2 - u1

	vec = vec - u2

	moho.document.fCameraTrack:SetValue(moho.frame, vec)
	moho.document:DepthSort()

	mouseEvent.view:DrawMe()
end

function LM_TrackCamera:OnMouseUp(moho, mouseEvent)
	moho:NewKeyframe(CHANNEL_CAMERA_TRACK)
	moho:UpdateUI()
end

function LM_TrackCamera:OnKeyDown(moho, keyEvent)
	if (keyEvent.ctrlKey) then
		local inc = 1
		if (keyEvent.shiftKey) then
			inc = 10
		end

		local m = LM.Matrix:new_local()
		moho.layer:GetFullTransform(moho.frame, m, moho.document)

		local fakeME = {}
		fakeME.view = keyEvent.view
		fakeME.pt = LM.Point:new_local()
		fakeME.pt:Set(keyEvent.view:Graphics():Width() / 2, keyEvent.view:Graphics():Height() / 2)
		fakeME.startPt = LM.Point:new_local()
		fakeME.startPt:Set(fakeME.pt)
		fakeME.vec = keyEvent.view:Point2Vec(fakeME.pt, m)
		fakeME.startVec = keyEvent.view:Point2Vec(fakeME.pt, m)
		fakeME.shiftKey = false
		fakeME.ctrlKey = false
		fakeME.altKey = keyEvent.altKey
		fakeME.penPressure = 0

		if (keyEvent.keyCode == LM.GUI.KEY_UP) then
			self:OnMouseDown(moho, fakeME)
			fakeME.pt.y = fakeME.pt.y - inc
			fakeME.vec = keyEvent.view:Point2Vec(fakeME.pt, m)
			self:OnMouseMoved(moho, fakeME)
			self:OnMouseUp(moho, fakeME)
		elseif (keyEvent.keyCode == LM.GUI.KEY_DOWN) then
			self:OnMouseDown(moho, fakeME)
			fakeME.pt.y = fakeME.pt.y + inc
			fakeME.vec = keyEvent.view:Point2Vec(fakeME.pt, m)
			self:OnMouseMoved(moho, fakeME)
			self:OnMouseUp(moho, fakeME)
		elseif (keyEvent.keyCode == LM.GUI.KEY_LEFT) then
			self:OnMouseDown(moho, fakeME)
			fakeME.pt.x = fakeME.pt.x - inc
			fakeME.vec = keyEvent.view:Point2Vec(fakeME.pt, m)
			self:OnMouseMoved(moho, fakeME)
			self:OnMouseUp(moho, fakeME)
		elseif (keyEvent.keyCode == LM.GUI.KEY_RIGHT) then
			self:OnMouseDown(moho, fakeME)
			fakeME.pt.x = fakeME.pt.x + inc
			fakeME.vec = keyEvent.view:Point2Vec(fakeME.pt, m)
			self:OnMouseMoved(moho, fakeME)
			self:OnMouseUp(moho, fakeME)
		end
	end
end

function LM_TrackCamera:OnInputDeviceEvent(moho, deviceEvent)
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
			
			moho.document:SetDirty()
			moho.document:PrepUndo(moho.layer, true)
			
			self.startVal:Set(moho.document.fCameraTrack.value)
			moho.document.fCameraTrack:AddKey(moho.frame)
			self.startRoll = moho.document.fCameraRoll.value
			self.startZoom = moho.document.fCameraZoom.value
			
			self.mtTranslate:Set(0.0, 0.0)
			self.mtScale = 1.0
			self.mtAngle = 0.0
		elseif (mtState == 3) then -- last finger up
			self.mtFingersTouching = 0
			moho:NewKeyframe(CHANNEL_CAMERA_TRACK)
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
					local newVal = LM.Vector3:new_local()
					moho.document:PrepUndo(moho.layer, true)
					moho.document:SetDirty()
					if (moho.frame == 0) then
						newVal:Set(0, 0, 3.7320508)
						moho.document.fCameraTrack:SetValue(0, newVal)
						moho.document.fCameraZoom:SetValue(0, 1)
						moho.document.fCameraRoll:SetValue(0, 0)

					else
						newVal:Set(moho.document.fCameraTrack:GetValue(0))
						moho.document.fCameraTrack:SetValue(moho.frame, newVal)
						moho.document.fCameraZoom:SetValue(moho.frame, moho.document.fCameraZoom:GetValue(0))
						moho.document.fCameraRoll:SetValue(moho.frame, moho.document.fCameraRoll:GetValue(0))
					end
					moho:SetCurFrame(moho.frame) -- force a refresh when editing a key at a different frame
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
			
			local v1 = LM.Vector2:new_local()
			local v2 = LM.Vector2:new_local()
			local vec = LM.Vector3:new_local()
			local u1 = LM.Vector3:new_local()
			local u2 = LM.Vector3:new_local()
			local m = LM.Matrix:new_local()
			
			deviceEvent.view:Graphics():ScreenToWorld(self.mtStartPt, v1)
			deviceEvent.view:Graphics():ScreenToWorld(mtMousePt + self.mtAccumTranslate, v2)
		
			vec:Set(self.startVal)
		
			u1:Set(v1.x, v1.y, 0)
			u2:Set(v2.x, v2.y, 0)
			if (deviceEvent.altKey) then
				u1:Set(0, 0, 0)
				u2:Set(0, 0, 2 * (mtMousePt.y - self.mtStartPt.y) / deviceEvent.view:Graphics():Height())
			elseif (deviceEvent.shiftKey) then
				local pt = LM.Point:new_local()
		
				pt:Set(mtMousePt)
				local dx = math.abs(mtMousePt.x - self.mtStartPt.x)
				local dy = math.abs(mtMousePt.y - self.mtStartPt.y)
				if (dx > dy * 3) then
					pt.y = self.mtStartPt.y
				else
					pt.x = self.mtStartPt.x
				end
				deviceEvent.view:Graphics():ScreenToWorld(pt, v2)
				u2:Set(v2.x, v2.y, 0)
			end
		
			m:Identity()
			m:Rotate(LM.Z_AXIS, moho.document.fCameraRoll.value)
			m:Rotate(LM.X_AXIS, -moho.document.fCameraPanTilt.value.x)
			m:Rotate(LM.Y_AXIS, -moho.document.fCameraPanTilt.value.y)
			m:Invert()
			m:Transform(u1)
			m:Transform(u2)
		
			u2 = u2 - u1
		
			vec = vec - u2
		
			moho.document.fCameraTrack:SetValue(moho.frame, vec)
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

function LM_TrackCamera:DrawMe(moho, view)
	if (not self.displayOn) then
		return
	end

	local startFrame = 0
	local endFrame = moho.document.fCameraTrack:Duration()

	if (endFrame - startFrame > 720) then
		if (endFrame > moho.frame + 360) then
			endFrame = moho.frame + 360
			startFrame = endFrame - 720
		else
			startFrame = moho.frame - 360
			endFrame = startFrame + 720
		end
	end
	if (startFrame < 0) then
		startFrame = 0
	end
	if (endFrame > 0) then
		local g = view:Graphics()
		local m = LM.Matrix:new_local()
		local vec = LM.Vector3:new_local()
		local oldVec = LM.Vector3:new_local()
		local tempLayer = MOHO.MohoLayer:new_local()

		g:SetColor(102, 152, 203)
		g:SetSmoothing(true)
		tempLayer:GetFullTransform(moho.frame, m, moho.document)
		for frame = 0, endFrame do
			vec:Set(moho.document.fCameraTrack:GetValue(frame))
			m:Transform(vec)
			if (frame > 0) then
				g:DrawLine(oldVec.x, oldVec.y, vec.x, vec.y)
			end
			if (moho.document.fCameraTrack:HasKey(frame)) then
				g:DrawFatMarker(vec.x, vec.y, 5)
			else
				g:DrawMarker(vec.x, vec.y)
			end
			oldVec:Set(vec)
		end
		g:SetSmoothing(false)
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_TrackCamera.CHANGE = MOHO.MSG_BASE
LM_TrackCamera.RESET = MOHO.MSG_BASE + 1
LM_TrackCamera.TOGGLE_DISPLAY = MOHO.MSG_BASE + 2
LM_TrackCamera.displayOn = false

function LM_TrackCamera:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/TrackCamera/Position=Position")))

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/TrackCamera/X=X:")))
	self.textX = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	layout:AddChild(self.textX)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/TrackCamera/Y=Y:")))
	self.textY = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	layout:AddChild(self.textY)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/TrackCamera/Z=Z:")))
	self.textZ = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	layout:AddChild(self.textZ)

	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/TrackCamera/Reset=Reset"), self.RESET))

	self.displayCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/TrackCamera/ShowPath=Show path"), self.TOGGLE_DISPLAY)
	layout:AddChild(self.displayCheck)
end

function LM_TrackCamera:UpdateWidgets(moho)
	self.textX:SetValue(moho.document.fCameraTrack.value.x)
	self.textY:SetValue(moho.document.fCameraTrack.value.y)
	self.textZ:SetValue(moho.document.fCameraTrack.value.z)
	self.displayCheck:SetValue(self.displayOn)
end

function LM_TrackCamera:HandleMessage(moho, view, msg)
	local newVal = LM.Vector3:new_local()

	if (msg == self.RESET) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		if (moho.frame == 0) then
			newVal:Set(0, 0, 3.7320508)
			moho.document.fCameraTrack:SetValue(0, newVal)
		else
			newVal:Set(moho.document.fCameraTrack:GetValue(0))
			moho.document.fCameraTrack:SetValue(moho.frame, newVal)
		end
		self:UpdateWidgets(moho)
		moho:NewKeyframe(CHANNEL_CAMERA_TRACK)
		moho:UpdateUI()
	elseif (msg == self.CHANGE) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()

		newVal.x = self.textX:FloatValue()
		newVal.y = self.textY:FloatValue()
		newVal.z = self.textZ:FloatValue()
		local vec = moho.document.fCameraTrack:GetValue(moho.frame) - newVal
		if (vec:Mag() > 0.0001) then
			moho.document.fCameraTrack:SetValue(moho.frame, newVal)
			moho:NewKeyframe(CHANNEL_CAMERA_TRACK)
			moho:UpdateUI()
		end
	elseif (msg == self.TOGGLE_DISPLAY) then
		self.displayOn = self.displayCheck:Value()
	end
end
