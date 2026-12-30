-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Magnet"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Magnet = {}

LM_Magnet.BASE_STR = 2145

function LM_Magnet:Name()
	return "Magnet"
end

function LM_Magnet:Version()
	return "6.0"
end

function LM_Magnet:Description()
	return MOHO.Localize("/Scripts/Tool/Magnet/Description=Move points within a radius of influence (hold <alt> to adjust radius, <ctrl/cmd> to select points)")
end

function LM_Magnet:Creator()
	return "Lost Marble LLC"
end

function LM_Magnet:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Magnet/Magnet=Magnet"))
end

function LM_Magnet:LoadPrefs(prefs)
	self.magnetRadius = prefs:GetFloat("LM_Magnet.magnetRadius", 0.5)
	self.falloffMode = prefs:GetInt("LM_Magnet.falloffMode", 0)
	self.selectedOnly = prefs:GetBool("LM_Magnet.selectedOnly", false)
end

function LM_Magnet:SavePrefs(prefs)
	prefs:SetFloat("LM_Magnet.magnetRadius", self.magnetRadius)
	prefs:SetInt("LM_Magnet.falloffMode", self.falloffMode)
	prefs:SetBool("LM_Magnet.selectedOnly", self.selectedOnly)
end

function LM_Magnet:NonDragMouseMove()
	return true -- Call MouseMoved() even if the mouse button is not down
end

function LM_Magnet:ResetPrefs()
	self.magnetRadius = 0.5
	self.falloffMode = 0
	self.selectedOnly = false
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Magnet.newMethod = false
LM_Magnet.magnetRadius = 0.5
LM_Magnet.selectedOnly = true
LM_Magnet.dragging = false
LM_Magnet.dragVec = LM.Vector2:new_local()
LM_Magnet.dragVec:Set(10000.0, 10000.0)
LM_Magnet.dragResize = false
LM_Magnet.selectionMode = false
LM_Magnet.startRadius = 0
LM_Magnet.falloffMode = 0 -- 0:smooth, 1:round, 2:exponential, 3:linear, 4:constant (probably not useful)

LM_Magnet.minVec = LM.Vector2:new_local()
LM_Magnet.maxVec = LM.Vector2:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Magnet:IsEnabled(moho)
	if (moho:CountPoints() > 0) then
		return true
	end
	return false
end

function LM_Magnet:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_Magnet:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_Magnet:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (mouseEvent.altKey) then
		self.dragResize = true
		self.startRadius = self.magnetRadius
		self.dragVec:Set(mouseEvent.drawingVec)
		mouseEvent.view:DrawMe()
		return
	elseif (mouseEvent.ctrlKey) then
		self.selectionMode = true
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseDown(moho, mouseEvent)
		return
	end

	self.dragging = true
	self.dragVec:Set(mouseEvent.drawingVec)

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	self.scaleList = {}
	for i = 0, mesh:CountPoints() - 1 do
		local pt = mesh:Point(i)
		if (not pt.fHidden and not (self.selectedOnly and not pt.fSelected)) then
			local v = pt.fPos - mouseEvent.drawingVec
			local magInfluence = v:Mag()

			if (self.newMethod) then
				-- new method (more similar to how bones work)
				-- however, the "strength" is set to a constant 0.5 - the user would need to be able to change this
				magInfluence = magInfluence * magInfluence
				magInfluence = 0.5 / (1 + magInfluence * magInfluence * 1000)
				if (magInfluence > 0.001 or (self.selectedOnly and pt.fSelected)) then
					pt.fSelected = true
					if (magInfluence <= 0.001) then
						magInfluence = 0.0
					end
					table.insert(self.scaleList, magInfluence)
				else
					pt.fSelected = false
				end
			else
				-- old method
				if (magInfluence <= self.magnetRadius or (self.selectedOnly and pt.fSelected)) then
					-- mark the point as selected, and compute the magnet's influence over it
					pt.fSelected = true
					if (self.falloffMode == 0) then -- smooth
						magInfluence = magInfluence / self.magnetRadius
						if (magInfluence > 1.0) then
							magInfluence = 1.0
						end
						magInfluence = LM.Slerp(magInfluence, 0, 1)
						magInfluence = 1.0 - magInfluence
					elseif (self.falloffMode == 1) then -- round
						magInfluence = magInfluence / self.magnetRadius
						if (magInfluence > 1.0) then
							magInfluence = 1.0
						end
						magInfluence = math.sqrt(1 - magInfluence * magInfluence)
						-- magInfluence = magInfluence * magInfluence
					elseif (self.falloffMode == 2) then -- exponential
						magInfluence = magInfluence / self.magnetRadius
						if (magInfluence > 1.0) then
							magInfluence = 1.0
						end
						magInfluence = magInfluence * magInfluence * magInfluence * magInfluence
						magInfluence = 1.0 - magInfluence
					elseif (self.falloffMode == 3) then -- linear
						magInfluence = 1.0 - magInfluence / self.magnetRadius
						if (magInfluence < 0.0) then
							magInfluence = 0.0
						end
					elseif (self.falloffMode == 4) then -- constant
						magInfluence = magInfluence / self.magnetRadius
						if (magInfluence > 1.0) then
							magInfluence = 0.0
						else
							magInfluence = 1.0
						end
					end
					table.insert(self.scaleList, magInfluence)
				else
					pt.fSelected = false
				end
			end
		end
	end

	mesh:PrepMovePoints()
	self.selList = MOHO.SelectedPointList(mesh)

	mouseEvent.view:DrawMe()
end

function LM_Magnet:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.dragResize) then
		self.magnetRadius = self.startRadius + (mouseEvent.pt.x - mouseEvent.startPt.x) / 600
		if (self.magnetRadius < 0.01) then
			self.magnetRadius = 0.01
		end
		if (self.magnetRadius > 5.0) then
			self.magnetRadius = 5.0
		end
		mouseEvent.view:DrawMe()
		return
	elseif (self.selectionMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseMoved(moho, mouseEvent)
		return
	end

	self.dragVec:Set(mouseEvent.drawingVec)

	if (not self.dragging) then
		mouseEvent.view:DrawMe()
		return
	end

	local offset = mouseEvent.drawingVec - mouseEvent.drawingStartVec

	for i, pt in ipairs(self.selList) do
		pt.fPos = pt.fTempPos + offset * self.scaleList[i]
	end

	moho:AddPointKeyframe(moho.drawingFrame)
	mouseEvent.view:DrawMe()
end

function LM_Magnet:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.dragging = false
	self.dragVec:Set(mouseEvent.drawingVec)

	if (self.dragResize) then
		self.dragResize = false
		mouseEvent.view:DrawMe()
		return
	elseif (self.selectionMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseUp(moho, mouseEvent)
		self.selectionMode = false
		mouseEvent.view:DrawMe()
		return
	end

	moho:AddPointKeyframe(moho.drawingFrame, nil, MOHO.MohoGlobals.EditMultipleKeys)
	moho:NewKeyframe(CHANNEL_POINT)
	moho:UpdateUI()

	self.selList = nil
	self.scaleList = nil
end

function LM_Magnet:OnKeyDown(moho, keyEvent)
	if (not self.dragging) then
		LM_SelectPoints:OnKeyDown(moho, keyEvent)
	end
end

function LM_Magnet:DrawMe(moho, view)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.selectionMode) then
		LM_SelectPoints:DrawMe(moho, view)
		return
	end

	MOHO.DrawToolSizeCircle(moho, view, self.dragVec, self.magnetRadius, self.dragResize)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_Magnet.CHANGE = MOHO.MSG_BASE
LM_Magnet.SMOOTH = MOHO.MSG_BASE + 1
LM_Magnet.CIRCULAR = MOHO.MSG_BASE + 2
LM_Magnet.EXPONENTIAL = MOHO.MSG_BASE + 3
LM_Magnet.LINEAR = MOHO.MSG_BASE + 4
LM_Magnet.CONSTANT = MOHO.MSG_BASE + 5
LM_Magnet.RESET = MOHO.MSG_BASE + 6
LM_Magnet.SELECTITEM = MOHO.MSG_BASE + 7

function LM_Magnet:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Magnet/MagnetRadius=Magnet radius")))
	self.radius = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_UFLOAT)
	self.radius:SetWheelInc(0.01)
	layout:AddChild(self.radius)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Magnet/Falloff=Falloff:")))
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/Magnet/FalloffMode=Falloff Mode"))
	self.menu:AddItem(MOHO.Localize("/Scripts/Tool/Magnet/Smooth=Smooth"), 0, self.SMOOTH)
	self.menu:AddItem(MOHO.Localize("/Scripts/Tool/Magnet/Circular=Circular"), 0, self.CIRCULAR)
	self.menu:AddItem(MOHO.Localize("/Scripts/Tool/Magnet/Exponential=Exponential"), 0, self.EXPONENTIAL)
	self.menu:AddItem(MOHO.Localize("/Scripts/Tool/Magnet/Linear=Linear"), 0, self.LINEAR)
	-- self.menu:AddItem(MOHO.Localize("/Scripts/Tool/Magnet/Constant=Constant"), 0, self.CONSTANT) -- is this useful for anything?

	self.menu:SetChecked(self.SMOOTH + self.falloffMode, true)
	self.popup = LM.GUI.PopupMenu(120, true)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	self.selectedCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Magnet/SelectedPointsOnly=Selected points only"), self.CHANGE)
	layout:AddChild(self.selectedCheck)

	--layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/Magnet/Reset=Reset"), self.RESET))
end

function LM_Magnet:UpdateWidgets(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.radius:SetValue(self.magnetRadius)
	self.menu:UncheckAll()
	self.menu:SetChecked(self.SMOOTH + self.falloffMode, true)
	self.popup:Redraw()
	self.selectedCheck:SetValue(self.selectedOnly)
end

function LM_Magnet:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.RESET) then
		self.magnetRadius = 0.5
		moho:UpdateUI()
	elseif (msg == self.CHANGE) then
		self.magnetRadius = self.radius:FloatValue()
		if (self.magnetRadius < 0.001) then
			self.magnetRadius = 0.001
		end
		self.selectedOnly = self.selectedCheck:Value()
	elseif (msg == self.SMOOTH) then
		self.falloffMode = 0
	elseif (msg == self.CIRCULAR) then
		self.falloffMode = 1
	elseif (msg == self.EXPONENTIAL) then
		self.falloffMode = 2
	elseif (msg == self.LINEAR) then
		self.falloffMode = 3
	elseif (msg == self.CONSTANT) then
		self.falloffMode = 4
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
