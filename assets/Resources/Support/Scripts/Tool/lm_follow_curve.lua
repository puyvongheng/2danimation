-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_FollowCurve"

-- **************************************************
-- General information about this script
-- **************************************************

LM_FollowCurve = {}

function LM_FollowCurve:Name()
	return "Follow Path"
end

function LM_FollowCurve:Version()
	return "7.0"
end

function LM_FollowCurve:Description()
	return MOHO.Localize("/Scripts/Tool/FollowCurve/Description=Click on a path to follow, and drag to set the position on the path (hold <alt> to bend layer)")
end

function LM_FollowCurve:Creator()
	return "Lost Marble LLC"
end

function LM_FollowCurve:UILabel()
	return(MOHO.Localize("/Scripts/Tool/FollowCurve/FollowPath=Follow Path"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_FollowCurve.followLayer = nil
LM_FollowCurve.followCurve = nil
LM_FollowCurve.followValue = 0.0

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_FollowCurve:IsEnabled(moho)
	return true
end

function LM_FollowCurve:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformLayer:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_FollowCurve:OnMouseDown(moho, mouseEvent)
	moho.document:PrepUndo(moho.layer, true)
	moho.document:SetDirty()

	local followLayer = nil
	local curveID = -1
	local segID = -1

	self.followLayer = moho.layer:GetFollowingLayer()
	self.followCurve = moho.layer:GetFollowingCurve()

	if (moho.frame == 0 or (self.followLayer == nil and self.followCurve == nil)) then
		self.followLayer = nil
		self.followCurve = nil
		followLayer, curveID, segID = mouseEvent.view:PickGlobalEdge(mouseEvent.pt, curveID, segID)
		if (curveID >= 0) then
			local meshLayer = moho:LayerAsVector(followLayer)
			local mesh = meshLayer:Mesh()
			local followCurve = mesh:Curve(curveID)
			self.followLayer = followLayer
			self.followCurve = followCurve
			moho.layer:SetFollowingCurve(followLayer, followCurve, self:GetClosestCurvePercent(moho, mouseEvent), mouseEvent.altKey)
			self.followValue = moho.layer.fFollowing.value
			if (not self.followCurve.fClosed) then
				self.followValue = self:GetClosestCurvePercent(moho, mouseEvent)
				self.followValue = LM.Clamp(self.followValue, 0.0, 1.0)
				moho.layer.fFollowing:SetValue(moho.layerFrame, self.followValue)
			end
			self.followValue = moho.layer.fFollowing.value
		else
			self.followLayer = nil
			moho.layer:SetFollowingCurve(nil, nil, 0, false)
		end
	else
		self.followLayer = moho.layer:GetFollowingLayer()
		self.followCurve = moho.layer:GetFollowingCurve()
		self.followValue = moho.layer.fFollowing.value
		self:OnMouseMoved(moho, mouseEvent);
	end

	moho.layer:UpdateCurFrame()
	mouseEvent.view:DrawMe()
end

function LM_FollowCurve:OnMouseMoved(moho, mouseEvent)
	if (self.followLayer == nil or self.followCurve == nil) then
		return
	end

	--[[
		Two ways of choosing the position along the curve, and I'm not sure which I prefer.
		1. Simple side-to-side dragging
		2. Choosing the point on the curve closest to the mouse
		#2 may be more intuitive, but could also be harder for the user to fine-tune, or to do looping movements on closed curves.
		
		What about this:
		#1 for closed curves (to facilitate looping around and around)
		#2 for open curves
	]]

	--[[
	-- Method 1
	local followValue = self.followValue + (mouseEvent.pt.x - mouseEvent.startPt.x) / 1000.0
	-- Method 2
	if (not self.followCurve.fClosed) then
		followValue = self:GetClosestCurvePercent(moho, mouseEvent)
		followValue = LM.Clamp(followValue, 0.0, 1.0)
	end
	]]

	-- Method 3 - Try to be smarter about wrapping around on closed curves
	local followValue = self:GetClosestCurvePercent(moho, mouseEvent)
	if (not self.followCurve.fClosed) then
		followValue = LM.Clamp(followValue, 0.0, 1.0)
	else
		local prevFollow = self.followValue - math.floor(self.followValue)
		if (followValue < prevFollow - 0.5) then
			-- positive wrap-around
			followValue = math.floor(self.followValue) + 1.0 + followValue
		elseif (followValue > prevFollow + 0.5) then
			-- negative wrap-around
			followValue = math.floor(self.followValue) - 1.0 + followValue
		else
			-- normal
			followValue = math.floor(self.followValue) + followValue
		end
		self.followValue = followValue
	end

	moho.layer.fFollowing:SetValue(moho.layerFrame, followValue)
	moho.layer:UpdateCurFrame()
	mouseEvent.view:DrawMe()
end

function LM_FollowCurve:OnMouseUp(moho, mouseEvent)
	moho:NewKeyframe(CHANNEL_LAYER_FOLLOW)
	moho:UpdateUI()
	self.followLayer = nil
	self.followCurve = nil
end

function LM_FollowCurve:GetClosestCurvePercent(moho, mouseEvent)
	if (self.followLayer == nil or self.followCurve == nil) then
		return 0
	end

	local matrix = LM.Matrix:new_local()

	self.followLayer:GetFullTransform(moho.frame, matrix, moho.document)
	local mouseVec = mouseEvent.view:Point2Vec(mouseEvent.pt, matrix)

	local percent = 0
	local minDistance = 1000000
	local minPercent = 0.5
	while (percent <= 1.01) do
		percent = percent + 0.001
		local testPt = self.followCurve:GetPercentLocation(percent)
		local testDistance = (testPt - mouseVec):SquaredMag()
		if (testDistance < minDistance) then
			minDistance = testDistance
			minPercent = percent
		end
	end
	
	return minPercent
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_FollowCurve.CHANGE = MOHO.MSG_BASE

function LM_FollowCurve:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/FollowCurve/Percentage=Percentage:")))
	self.percentage = LM.GUI.TextControl(0, "00.0000", self.CHANGE, LM.GUI.FIELD_FLOAT)
	self.percentage:SetPercentageMode(true)
	self.percentage:SetWheelInc(1.0)
	layout:AddChild(self.percentage)
end

function LM_FollowCurve:UpdateWidgets(moho)
	self.followLayer = moho.layer:GetFollowingLayer()
	self.followCurve = moho.layer:GetFollowingCurve()

	if (self.followLayer == nil or self.followCurve == nil) then
		self.percentage:Enable(false)
		self.percentage:SetValue("")
		return
	end
	self.percentage:Enable(true)
	self.percentage:SetValue(moho.layer.fFollowing.value)
	self.followLayer = nil
	self.followCurve = nil
end

function LM_FollowCurve:HandleMessage(moho, view, msg)
	self.followLayer = moho.layer:GetFollowingLayer()
	self.followCurve = moho.layer:GetFollowingCurve()

	if (self.followLayer == nil or self.followCurve == nil) then
		return
	end

	if (msg == self.CHANGE) then
		local followLayer = moho.layer:GetFollowingLayer()
		local followCurve = moho.layer:GetFollowingCurve()

		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()
		local followValue = self.percentage:FloatValue()
		if (followCurve ~= nil and (not followCurve.fClosed)) then
			followValue = LM.Clamp(followValue, 0.0, 1.0)
		end
		moho.layer.fFollowing:SetValue(moho.layerFrame, followValue)
		view:DrawMe()
		moho:NewKeyframe(CHANNEL_LAYER_FOLLOW)
		moho:UpdateUI()
	end
	self.followLayer = nil
	self.followCurve = nil
end
