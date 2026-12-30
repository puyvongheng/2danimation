-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_VideoTracking"

-- **************************************************
-- General information about this script
-- **************************************************

LM_VideoTracking = {}

function LM_VideoTracking:Name()
	return "Video Tracking"
end

function LM_VideoTracking:Version()
	return "6.0"
end

function LM_VideoTracking:Description()
	return MOHO.Localize("/Scripts/Tool/VideoTracking/Description=Track moving points in a video layer")
end

function LM_VideoTracking:Creator()
	return "Lost Marble LLC"
end

function LM_VideoTracking:UILabel()
	return(MOHO.Localize("/Scripts/Tool/VideoTracking/VideoTracking=Video Tracking"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_VideoTracking.dragging = false
LM_VideoTracking.selPoint = nil
LM_VideoTracking.prevVec = nil
LM_VideoTracking.movedPt = false
LM_VideoTracking.limitMsg = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_VideoTracking:IsEnabled(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer) then
		if ((imageLayer:IsMovieLayer()) or (imageLayer:IsImageSequenceLayer())) then
			return true
		else
			return false
		end
	end
	return false
end

function LM_VideoTracking:IsRelevant(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer) then
		if ((imageLayer:IsMovieLayer()) or (imageLayer:IsImageSequenceLayer())) then
			return true
		else
			return false
		end
	end
	return false
end

function LM_VideoTracking:OnMouseDown(moho, mouseEvent)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	self.limitMsg = false
	self.selPoint = nil
	self.movedPt = false

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	local imageVec = LM.Vector2:new_local()
	imageLayer:LayerToImage(mouseEvent.vec, imageVec)

	self.toolMode = self.ADD_MOVE
	for i = 0, imageLayer:CountTrackingPoints() - 1 do
		local pt = imageLayer:GetTrackingPoint(i)
		pt.fSelected = false
		local v = pt.fAnimPos.value - imageVec
		local dist = v:Mag()
		if (dist <= pt.fSearchRadius + 2 and moho.layerFrame >= pt:StartFrame() and moho.layerFrame <= pt.fLastFrame) then
			self.selPoint = pt
			if (dist >= pt.fSearchRadius - 2 and dist <= pt.fSearchRadius + 2) then
				self.toolMode = self.RESIZE_SEARCH
			elseif (dist >= pt.fCompareRadius - 2 and dist <= pt.fCompareRadius + 2) then
				self.toolMode = self.RESIZE_COMPARE
			end
		end
	end

	if (self.selPoint == nil and self.toolMode == self.ADD_MOVE) then
		self.selPoint = imageLayer:AddTrackingPoint(imageVec, moho.frame)
		if (self.selPoint == nil) then
			self.limitMsg = true
		end
		self.movedPt = true
	end

	if (self.selPoint ~= nil) then
		self.selPoint.fSelected = true;
		self.dragging = true
	end
	self.prevVec = imageVec

	mouseEvent.view:DrawMe()
	moho:UpdateSelectedChannels()
end

function LM_VideoTracking:OnMouseMoved(moho, mouseEvent)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	local imageVec = LM.Vector2:new_local()
	imageLayer:LayerToImage(mouseEvent.vec, imageVec)

	if (self.dragging and self.selPoint ~= nil) then
		if (self.toolMode == self.ADD_MOVE) then
			local newOffset = imageVec - self.prevVec
			if (newOffset:Mag() >= 1.0) then
				self.selPoint.fAnimPos:SetValue(moho.layerFrame, self.selPoint.fAnimPos.value + newOffset)
				self.prevVec = imageVec
				self.movedPt = true
			end
		elseif (self.toolMode == self.RESIZE_COMPARE) then
			local newRadius = self.selPoint.fCompareRadius + (imageVec - self.selPoint.fAnimPos.value):Mag() - (self.prevVec - self.selPoint.fAnimPos.value):Mag()
			if (math.abs(newRadius - self.selPoint.fCompareRadius) < 0.5) then
				return
			end
			self.selPoint.fCompareRadius = newRadius
			if (self.selPoint.fCompareRadius < 1) then
				self.selPoint.fCompareRadius = 1
			elseif (self.selPoint.fCompareRadius > 32) then
				self.selPoint.fCompareRadius = 32
			end
			if (self.selPoint.fCompareRadius > self.selPoint.fSearchRadius) then
				self.selPoint.fCompareRadius = self.selPoint.fSearchRadius
			end
			self.prevVec = imageVec
			self.movedPt = true
		elseif (self.toolMode == self.RESIZE_SEARCH) then
			local newRadius = self.selPoint.fSearchRadius + (imageVec - self.selPoint.fAnimPos.value):Mag() - (self.prevVec - self.selPoint.fAnimPos.value):Mag()
			if (math.abs(newRadius - self.selPoint.fCompareRadius) < 0.5) then
				return
			end
			self.selPoint.fSearchRadius = newRadius
			if (self.selPoint.fSearchRadius < self.selPoint.fCompareRadius) then
				self.selPoint.fSearchRadius = self.selPoint.fCompareRadius
			elseif (self.selPoint.fSearchRadius > 256) then
				self.selPoint.fSearchRadius = 256
			end
			self.prevVec = imageVec
			self.movedPt = true
		end
	end

	mouseEvent.view:DrawMe()
end

function LM_VideoTracking:OnMouseUp(moho, mouseEvent)
	if (self.limitMsg) then
		LM.GUI.Alert(LM.GUI.ALERT_WARNING, MOHO.Localize("/Scripts/Tool/VideoTracking/MaxTrackingPoints=No more than 3 tracking points are allowed."))
	end
	self.limitMsg = false
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	if (self.dragging and self.selPoint ~= nil and self.movedPt) then
		imageLayer:StartTracking(self.selPoint)
		if (self.selPoint.fAnimPos:HasKey(moho.layerFrame - 2)) then
			-- When the user corects a tracking point, delete one previous frame to avoid a sudden jump to the correct location.
			self.selPoint.fAnimPos:DeleteKey(moho.layerFrame - 1)
		end
		moho:UpdateUI()
	end

	self.dragging = false
	self.selPoint = nil
	self.movedPt = false
	moho:UpdateSelectedChannels()
end

function LM_VideoTracking:OnKeyDown(moho, keyEvent)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	if ((keyEvent.keyCode == LM.GUI.KEY_DELETE) or (keyEvent.keyCode == LM.GUI.KEY_BACKSPACE)) then
		moho.document:PrepUndo(moho.layer)
		moho.document:SetDirty()
		imageLayer:DeleteSelectedTrackingPoints()
		keyEvent.view:DrawMe()
		moho:UpdateSelectedChannels()
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_VideoTracking.CHANGE_NAME = MOHO.MSG_BASE
LM_VideoTracking.STOP = MOHO.MSG_BASE + 1
LM_VideoTracking.FILTER = MOHO.MSG_BASE + 2
LM_VideoTracking.ADD_MOVE = MOHO.MSG_BASE + 3
LM_VideoTracking.RESIZE_COMPARE = MOHO.MSG_BASE + 4
LM_VideoTracking.RESIZE_SEARCH = MOHO.MSG_BASE + 5
LM_VideoTracking.toolMode = LM_VideoTracking.ADD_MOVE

function LM_VideoTracking:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/VideoTracking/TrackerName=Tracker name:")))

	self.trackerName = LM.GUI.TextControl(0, "Room For a Big Long Name", self.CHANGE_NAME, LM.GUI.FIELD_TEXT)
	self.trackerName:SetValue("")
	layout:AddChild(self.trackerName)

	self.stopButton = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/VideoTracking/SetLastFrame=Set Last Frame"), self.STOP)
	layout:AddChild(self.stopButton)

	self.filterButton = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/VideoTracking/SmoothMotion=Smooth Motion"), self.FILTER)
	layout:AddChild(self.filterButton)
end

function LM_VideoTracking:UpdateWidgets(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	self.selPoint = nil
	for i = 0, imageLayer:CountTrackingPoints() - 1 do
		local pt = imageLayer:GetTrackingPoint(i)
		if (pt.fSelected) then
			self.selPoint = pt
		end
	end

	if (self.selPoint ~= nil) then
		self.trackerName:SetValue(self.selPoint:Name())
		self.trackerName:Enable(true)
		self.stopButton:Enable(true)
		self.filterButton:Enable(true)
	else
		self.trackerName:SetValue("")
		self.trackerName:Enable(false)
		self.stopButton:Enable(false)
		self.filterButton:Enable(false)
	end
end

function LM_VideoTracking:HandleMessage(moho, view, msg)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	self.selPoint = nil
	for i = 0, imageLayer:CountTrackingPoints() - 1 do
		local pt = imageLayer:GetTrackingPoint(i)
		if (pt.fSelected) then
			self.selPoint = pt
		end
	end

	if (msg == self.CHANGE_NAME) then
		if (self.selPoint ~= nil) then
			moho.document:PrepUndo(moho.layer)
			moho.document:SetDirty()
			self.selPoint:SetName(self.trackerName:Value())
		end
	elseif (msg == self.STOP) then
		if (self.selPoint ~= nil) then
			moho.document:PrepUndo(moho.layer)
			moho.document:SetDirty()
			self.selPoint.fLastFrame = moho.layerFrame
		end
	elseif (msg == self.FILTER) then
		if (self.selPoint ~= nil) then
			moho.document:PrepUndo(moho.layer)
			moho.document:SetDirty()
			for i = self.selPoint.fAnimPos:GetKeyWhen(0) + 1, self.selPoint.fAnimPos:Duration() - 1 do
				if ((i ~= 0) and (i % 2 ~= 1)) then
					if (self.selPoint.fAnimPos:HasKey(i - 1)) then
						self.selPoint.fAnimPos:DeleteKey(i)
					end
				end
			end
			moho:UpdateUI()
		end
	end
end
