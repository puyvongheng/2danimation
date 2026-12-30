-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_SelectBone"

-- **************************************************
-- General information about this script
-- **************************************************

LM_SelectBone = {}

LM_SelectBone.BASE_STR = 2285

function LM_SelectBone:Name()
	return "Select Bone"
end

function LM_SelectBone:Version()
	return "6.0"
end

function LM_SelectBone:Description()
	return MOHO.Localize("/Scripts/Tool/SelectBone/Description=Click to select a bone (hold <shift> or <ctrl/cmd> to select more than one bone)")
end

function LM_SelectBone:Creator()
	return "Lost Marble LLC"
end

function LM_SelectBone:UILabel()
	return(MOHO.Localize("/Scripts/Tool/SelectBone/SelectBone=Select Bone"))
end

function LM_SelectBone:LoadPrefs(prefs)
	self.lassoMode = prefs:GetBool("LM_SelectBone.lassoMode", false)
end

function LM_SelectBone:SavePrefs(prefs)
	prefs:SetBool("LM_SelectBone.lassoMode", self.lassoMode)
end

function LM_SelectBone:ResetPrefs()
	self.lassoMode = false
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_SelectBone.selBoneID = -1
LM_SelectBone.selRect = LM.Rect:new_local()
LM_SelectBone.previousX = 0
LM_SelectBone.previousY = 0
LM_SelectBone.isMouseDragging = false
LM_SelectBone.savedMainlineFrame = 0

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_SelectBone:ShouldUseParentSkeleton(moho)
	if (not moho.layer:IsBoneType()) then
		return true
	end
	return false
end

function LM_SelectBone:IsEnabled(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
		end
		if (skel == nil) then
			return false
		end
	end
	return true
end

function LM_SelectBone:IsRelevant(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
		end
		if (skel == nil) then
			return false
		end
	end
	return true
end

function LM_SelectBone:OnMouseDown(moho, mouseEvent)
	self.isMouseDragging = true

	self.selRect.left = -10
	self.selRect.top = -10
	self.selRect.right = -5
	self.selRect.bottom = -5

	-- Try to select a bone by clicking on it
	self:Select(moho, mouseEvent.pt, mouseEvent.vec, mouseEvent.view, mouseEvent.shiftKey, mouseEvent.ctrlKey)

	-- If no bone was selected, start dragging out a marquee selection
	local lassoMode = false
	self.ctrlKeySelection = false
	if (self.lassoMode) then
		if (not(mouseEvent.ctrlKey)) then
			lassoMode = true
		else
			self.ctrlKeySelection = true
		end
	else
		if (mouseEvent.ctrlKey) then
			lassoMode = true
			self.ctrlKeySelection = true
		end
	end

	mouseEvent.view:DrawMe()
	if (self.selBoneID == -1) then
		if (lassoMode) then
			self.lassoList = { { mouseEvent.startPt.x, mouseEvent.startPt.y } }
			self.previousX = mouseEvent.startPt.x
			self.previousY = mouseEvent.startPt.y
		else
			self.selRect.left = mouseEvent.startPt.x
			self.selRect.top = mouseEvent.startPt.y
			self.selRect.right = mouseEvent.pt.x
			self.selRect.bottom = mouseEvent.pt.y
			mouseEvent.view:Graphics():SelectionRect(self.selRect)
		end
	end
end

function LM_SelectBone:OnMouseMoved(moho, mouseEvent)
	--self:Select(moho, mouseEvent.pt, mouseEvent.vec, mouseEvent.view, mouseEvent.shiftKey, mouseEvent.ctrlKey)
	if (self.selBoneID >= 0) then
		return
	end

	local lassoMode = false
	if (self.lassoMode) then
		if (not(self.ctrlKeySelection)) then
			lassoMode = true
		end
	else
		if (self.ctrlKeySelection) then
			lassoMode = true
		end
	end

	if (lassoMode) then
		local g = mouseEvent.view:Graphics()

		g:SetSmoothing(true)
		g:Push()
		local m = g:CurrentTransform()
		m:Invert()
		g:ApplyMatrix(m)
		g:SetColor(MOHO.MohoGlobals.SelCol)
		g:MoveTo(self.previousX, self.previousY)
		g:LineTo(mouseEvent.pt.x, mouseEvent.pt.y)
		g:Pop()
		g:SetSmoothing(false)
		mouseEvent.view:RefreshView()

		table.insert(self.lassoList, { mouseEvent.pt.x, mouseEvent.pt.y })
		self.previousX = mouseEvent.pt.x
		self.previousY = mouseEvent.pt.y
	else
		mouseEvent.view:Graphics():SelectionRect(self.selRect)
		self.selRect.right = mouseEvent.pt.x
		self.selRect.bottom = mouseEvent.pt.y
		mouseEvent.view:Graphics():SelectionRect(self.selRect)
		mouseEvent.view:RefreshView()
	end
	mouseEvent.view:DrawMe()
end

function LM_SelectBone:OnMouseUp(moho, mouseEvent)
	if (self.selBoneID >= 0) then
		return
	end

	self.isMouseDragging = false

	local lassoMode = false
	if (self.lassoMode) then
		if (not(self.ctrlKeySelection)) then
			lassoMode = true
		end
	else
		if (self.ctrlKeySelection) then
			lassoMode = true
		end
	end

	if (lassoMode) then
		-- draw the finalized lasso outline
		local g = mouseEvent.view:Graphics()

		g:SetSmoothing(true)
		g:Push()
		local m = g:CurrentTransform()
		m:Invert()
		g:ApplyMatrix(m)
		g:SetColor(MOHO.MohoGlobals.SelCol)
		g:MoveTo(self.previousX, self.previousY)
		g:LineTo(mouseEvent.startPt.x, mouseEvent.startPt.y)
		g:Pop()
		g:SetSmoothing(false)
		mouseEvent.view:RefreshView()
		LM.Snooze(100)
	end

	-- 1 - Draw the selection shape, either a lasso or a rectangle
	local end1 = LM.Vector2:new_local()
	local end2 = LM.Vector2:new_local()
	local g = mouseEvent.view:Graphics()
	g:Clear(0, 0, 0, 0)
	g:Push()
	local m = g:CurrentTransform()
	m:Invert()
	g:ApplyMatrix(m)
	g:SetColor(255, 255, 255, 255)
	g:BeginShape()
	if (lassoMode) then
		for i = 1, #self.lassoList - 1 do
			end1:Set(self.lassoList[i][1], self.lassoList[i][2])
			end2:Set(self.lassoList[i + 1][1], self.lassoList[i + 1][2])
			g:AddLine(end1, end2)
		end
		end1:Set(self.lassoList[#self.lassoList][1], self.lassoList[#self.lassoList][2])
		end2:Set(self.lassoList[1][1], self.lassoList[1][2])
		g:AddLine(end1, end2)
	else
		end1:Set(mouseEvent.startPt.x, mouseEvent.startPt.y)
		end2:Set(mouseEvent.pt.x, mouseEvent.startPt.y)
		g:AddLine(end1, end2)
		
		end1:Set(end2.x, end2.y)
		end2:Set(mouseEvent.pt.x, mouseEvent.pt.y)
		g:AddLine(end1, end2)
		
		end1:Set(end2.x, end2.y)
		end2:Set(mouseEvent.startPt.x, mouseEvent.pt.y)
		g:AddLine(end1, end2)
		
		end1:Set(end2.x, end2.y)
		end2:Set(mouseEvent.startPt.x, mouseEvent.startPt.y)
		g:AddLine(end1, end2)
	end
	g:EndShape()
	g:Pop()
	-- test code to view the lasso's shape
	--mouseEvent.view:RefreshView()
	--LM.Snooze(1000)

	-- 2 - Do hit testing on the selection shape
	local v = LM.Vector2:new_local()
	local screenPt = LM.Point:new_local()
	local m = LM.Matrix:new_local()
	local parentSkeleton = false
	local skel = moho:Skeleton()
	moho.layer:GetFullTransform(moho.frame, m, moho.document)
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
			parentSkeleton = true
			moho.layer:ControllingBoneLayer():GetFullTransform(moho.frame, m, moho.document)
		end
	end

	if (skel ~= nil) then
		for i = 0, skel:CountBones() - 1 do
			local bone = skel:Bone(i)
			if ((not bone.fHidden) and bone:IsGroupVisible()) then
				local boneMatrix = bone.fMovedMatrix
				if (moho.frame == 0) then
					boneMatrix = bone.fRestMatrix
				end
				for j = 0, 10 do
					v:Set(bone.fLength * j / 10.0, 0)
					boneMatrix:Transform(v)
					m:Transform(v)
					g:WorldToScreen(v, screenPt)
					if (g:IsFullWhite(screenPt)) then
						if (mouseEvent.shiftKey) then
							bone.fSelected = not bone.fSelected
						else
							bone.fSelected = true
						end
						break
					end
				end
			end
		end
	end

	self.lassoList = nil

	mouseEvent.view:DrawMe()
	moho:UpdateSelectedChannels()
end

function LM_SelectBone:Select(moho, mousePt, mouseVec, mouseView, shiftSelect, ctrlSelect)
	self.selBoneID = -1

	local parentSkeleton = false
	local skel = moho:Skeleton()
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
			parentSkeleton = true
		end
		if (skel == nil) then
			return
		end
	end

	local id = -1
	if (parentSkeleton) then
		id = mouseView:PickBone(mousePt, mouseVec, moho.layer:ControllingBoneLayer(), true)
	else
		id = mouseView:PickBone(mousePt, mouseVec, moho.layer, true)
	end
	self.selBoneID = id

	if (shiftSelect) then
		if (id >= 0) then
			skel:Bone(id).fSelected = true
		end
	elseif (ctrlSelect) then
		if (id >= 0) then
			skel:Bone(id).fSelected = not skel:Bone(id).fSelected
		end
	else
		for i = 0, skel:CountBones() - 1 do
			skel:Bone(i).fSelected = (i == id)
		end
	end

	moho:UpdateBonePointSelection()
	mouseView:DrawMe()
	moho:UpdateSelectedChannels()
end

function LM_SelectBone:OnKeyDown(moho, keyEvent)
	local skel = moho:Skeleton()
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
		end
		if (skel == nil) then
			return
		end
	end

	if (keyEvent.keyCode == LM.GUI.KEY_UP and not keyEvent.ctrlKey) then
		for i = 0, skel:CountBones() - 1 do
			if (skel:Bone(i).fSelected) then
				local pID = skel:Bone(i).fParent
				if (pID >= 0) then
					skel:Bone(i).fSelected = false
					skel:Bone(pID).fSelected = true
				end
				break
			end
		end
		moho:UpdateBonePointSelection()
		keyEvent.view:DrawMe()
		moho:UpdateSelectedChannels()
	elseif (keyEvent.keyCode == LM.GUI.KEY_DOWN and not keyEvent.ctrlKey) then
		for i = 0, skel:CountBones() - 1 do
			if (skel:Bone(i).fSelected) then
				local childID = -1
				if (skel:CountBoneChildren(i) == 1) then
					childID = skel:GetFirstChildBone(i)
				end
				if (childID >= 0) then
					skel:Bone(i).fSelected = false
					skel:Bone(childID).fSelected = true
				end
				break
			end
		end
		moho:UpdateBonePointSelection()
		keyEvent.view:DrawMe()
		moho:UpdateSelectedChannels()
	elseif ((keyEvent.keyCode == LM.GUI.KEY_DELETE) or (keyEvent.keyCode == LM.GUI.KEY_BACKSPACE)) then
		if (moho.layer:IsBoneType() and (moho.layerFrame == 0 or not moho:DisableDrawingTools())) then
			local boneLayer = moho:LayerAsGroup(moho.layer)
			moho.document:PrepUndo(moho.layer, false)
			moho.document:SetDirty()
			keepTrying = true
			while keepTrying do
				keepTrying = false
				for i = 0, skel:CountBones() - 1 do
					if (skel:Bone(i).fSelected) then
						for j = 0, boneLayer:CountLayers() - 1 do
							boneLayer:Layer(j):DeleteParentBone(i)
						end
						skel:DeleteBone(i)
						keepTrying = true
						break
					end
				end
			end
			moho:SetCurFrame(moho.frame) -- trigger an update of all the bones in case they're undergoing a preview with the manipulate bones tool or something
			keyEvent.view:DrawMe()
		end
	end
end

function LM_SelectBone:DrawMe(moho, view)
	if (self.isMouseDragging) then
		local g = view:Graphics()
		local lassoMode = false
		if (self.lassoMode) then
			if (not(self.ctrlKeySelection)) then
				lassoMode = true
			end
		else
			if (self.ctrlKeySelection) then
				lassoMode = true
			end
		end

		if (lassoMode and self.lassoList) then
			g:SetSmoothing(true)
			g:Push()
			local m = g:CurrentTransform()
			m:Invert()
			g:ApplyMatrix(m)
			g:SetColor(MOHO.MohoGlobals.SelCol)
			g:MoveTo(self.lassoList[1][1], self.lassoList[1][2])
			for i = 2, #self.lassoList do
				g:LineTo(self.lassoList[i][1], self.lassoList[i][2])
			end
			g:Pop()
			g:SetSmoothing(false)
		else
			g:SelectionRect(self.selRect)
		end
	end
end

-- **************************************************
-- Bone constraints dialog
-- **************************************************

local LM_SelectBoneDialog = {}

function LM_SelectBoneDialog:new()
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Tool/SelectBone/BoneConstraints=Bone Constraints"), LM_SelectBoneDialog)
	local l = d:GetLayout()

	l:PushV(LM.GUI.ALIGN_LEFT, 0)

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Constraints=Constraints")), LM.GUI.ALIGN_LEFT)
	l:AddPadding()

	l:PushH(LM.GUI.ALIGN_FILL)
		d.angleConstraints = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/AngleConstraints=Angle constraints"), LM_SelectBone.DLOG_CHANGE)
		l:AddChild(d.angleConstraints, LM.GUI.ALIGN_LEFT)
		l:AddPadding(0)
		d.minAngle = LM.GUI.TextControl(0, "0000.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_FLOAT)
		d.minAngle:SetUnits(LM.GUI.UNIT_DEGREES)
		d.minAngle:SetWheelInc(5)
		l:AddChild(d.minAngle)
		d.maxAngle = LM.GUI.TextControl(0, "0000.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_FLOAT)
		d.maxAngle:SetUnits(LM.GUI.UNIT_DEGREES)
		d.maxAngle:SetWheelInc(5)
		l:AddChild(d.maxAngle)
	l:Pop()

	if (MOHO.IsMohoPro()) then
--		l:AddPadding()

		d.fixedAngle = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/IndependentAngle=Independent angle"), LM_SelectBone.DLOG_CHANGE)
		l:AddChild(d.fixedAngle, LM.GUI.ALIGN_LEFT)

		l:PushH(LM.GUI.ALIGN_FILL)
			d.squashScaling = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/SquashAndStretchScaling=Squash and stretch scaling"), LM_SelectBone.DLOG_CHANGE)
			l:AddChild(d.squashScaling, LM.GUI.ALIGN_LEFT)

			l:AddPadding(0)

			d.maxStretchScaling = LM.GUI.TextControl(0, "0000.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			d.maxStretchScaling:SetPercentageMode(true)
			d.maxStretchScaling:SetWheelInc(0.1)
			l:AddChild(d.maxStretchScaling, LM.GUI.ALIGN_LEFT)
		l:Pop()

		l:AddPadding()
		l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)
		l:AddPadding()

		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/InverseKinematics=Inverse Kinematics")), LM.GUI.ALIGN_LEFT)
		l:AddPadding()

		l:PushH()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Target=Target")), LM.GUI.ALIGN_LEFT)

			l:AddPadding()

			d.targetMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/SelectBone/SelectBone=Select Bone"))
			d.targetPopup = LM.GUI.PopupMenu(128, true)
			d.targetPopup:SetMenu(d.targetMenu)
			l:AddChild(d.targetPopup)
		l:Pop()

		d.ignoredByIK = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/IgnoredByIK=Ignored by IK"), LM_SelectBone.DLOG_CHANGE)
		l:AddChild(d.ignoredByIK, LM.GUI.ALIGN_LEFT)

		d.arcSolver = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/ArcIKSolver=Arc IK solver"), LM_SelectBone.DLOG_CHANGE)
		l:AddChild(d.arcSolver, LM.GUI.ALIGN_LEFT)

		l:PushH(LM.GUI.ALIGN_FILL)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/MaximumIKStretching=Maximum IK stretching")), LM.GUI.ALIGN_LEFT)

			l:AddPadding()

			d.maxAutoScaling = LM.GUI.TextControl(0, "0000.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			d.maxAutoScaling:SetPercentageMode(true)
			d.maxAutoScaling:SetWheelInc(0.1)
			l:AddChild(d.maxAutoScaling, LM.GUI.ALIGN_LEFT)
		l:Pop()
	end

	l:AddPadding()
	l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)
	l:AddPadding()

	l:PushH(LM.GUI.ALIGN_FILL)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/ControlBones=Control Bones")), LM.GUI.ALIGN_LEFT)
		if (MOHO.IsMohoPro()) then
			l:AddPadding(0)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Delay=Delay")), LM.GUI.ALIGN_LEFT)
		end
	l:Pop()
	l:AddPadding()

	l:PushH(LM.GUI.ALIGN_FILL)
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Angle=Angle")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Position=Position")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Scale=Scale")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		
		l:PushV()
			d.acMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/SelectBone/SelectBone=Select Bone"))
			d.acPopup = LM.GUI.PopupMenu(128, true)
			d.acPopup:SetMenu(d.acMenu)
			l:AddChild(d.acPopup)
			
			d.pcMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/SelectBone/SelectBone=Select Bone"))
			d.pcPopup = LM.GUI.PopupMenu(128, true)
			d.pcPopup:SetMenu(d.pcMenu)
			l:AddChild(d.pcPopup)
			
			d.scMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/SelectBone/SelectBone=Select Bone"))
			d.scPopup = LM.GUI.PopupMenu(128, true)
			d.scPopup:SetMenu(d.scMenu)
			l:AddChild(d.scPopup)
		l:Pop()
		
		l:PushV()
			d.angleControl = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_FLOAT)
			d.angleControl:SetPercentageMode(true)
			l:AddChild(d.angleControl, LM.GUI.ALIGN_LEFT)

			l:PushH(LM.GUI.ALIGN_LEFT)
				d.posControlX = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_FLOAT)
				d.posControlX:SetPercentageMode(true)
				l:AddChild(d.posControlX)
				d.posControlY = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_FLOAT)
				l:AddChild(d.posControlY)
				d.posControlY:SetPercentageMode(true)
			l:Pop()
			
			d.scaleControl = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_FLOAT)
			d.scaleControl:SetPercentageMode(true)
			l:AddChild(d.scaleControl, LM.GUI.ALIGN_LEFT)
		l:Pop()
		
		if (MOHO.IsMohoPro()) then
			l:AddPadding(0)

			l:PushV()
				d.angleControlDelay = LM.GUI.TextControl(0, "0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_INT)
				d.angleControlDelay:SetUnits(LM.GUI.UNIT_FRAMES)
				l:AddChild(d.angleControlDelay)
				
				d.posControlDelay = LM.GUI.TextControl(0, "0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_INT)
				d.posControlDelay:SetUnits(LM.GUI.UNIT_FRAMES)
				l:AddChild(d.posControlDelay)
				
				d.scaleControlDelay = LM.GUI.TextControl(0, "0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_INT)
				d.scaleControlDelay:SetUnits(LM.GUI.UNIT_FRAMES)
				l:AddChild(d.scaleControlDelay)
			l:Pop()
		end
	l:Pop()

	l:AddPadding()
	l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)
	l:AddPadding()

	d.boneDynamics = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/BoneDynamics=Bone dynamics"), LM_SelectBone.DLOG_CHANGE)
	l:AddChild(d.boneDynamics, LM.GUI.ALIGN_LEFT)
	l:AddPadding()

	l:PushH(LM.GUI.ALIGN_FILL)
		l:PushV()
			l:AddChild(LM.GUI.StaticText(""), LM.GUI.ALIGN_LEFT)
			d.angleDynamics = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/Angle=Angle"), LM_SelectBone.DLOG_CHANGE)
			l:AddChild(d.angleDynamics, LM.GUI.ALIGN_LEFT)
			if (MOHO.IsMohoPro()) then
				d.posDynamics = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/Position=Position"), LM_SelectBone.DLOG_CHANGE)
				l:AddChild(d.posDynamics, LM.GUI.ALIGN_LEFT)
				d.scaleDynamics = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/Scale=Scale"), LM_SelectBone.DLOG_CHANGE)
				l:AddChild(d.scaleDynamics, LM.GUI.ALIGN_LEFT)
			end
			d.windDynamics = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/Wind=Wind"), LM_SelectBone.DLOG_CHANGE)
			l:AddChild(d.windDynamics, LM.GUI.ALIGN_LEFT)
		l:Pop()

		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Torque=Torque")), LM.GUI.ALIGN_LEFT)

			d.torque = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			d.torque:SetWheelInc(0.1)
			d.torque:SetMaxDecimalPlaces(2)
			l:AddChild(d.torque)
			
			if (MOHO.IsMohoPro()) then
				d.posTorque = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.posTorque:SetWheelInc(0.1)
				d.posTorque:SetMaxDecimalPlaces(2)
				l:AddChild(d.posTorque)
				
				d.scaleTorque = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.scaleTorque:SetWheelInc(0.1)
				d.scaleTorque:SetMaxDecimalPlaces(2)
				l:AddChild(d.scaleTorque)
			end
		l:Pop()

		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Spring=Spring")), LM.GUI.ALIGN_LEFT)
			
			d.spring = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			d.spring:SetWheelInc(0.1)
			d.spring:SetMaxDecimalPlaces(2)
			l:AddChild(d.spring)
			
			if (MOHO.IsMohoPro()) then
				d.posSpring = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.posSpring:SetWheelInc(0.1)
				d.posSpring:SetMaxDecimalPlaces(2)
				l:AddChild(d.posSpring)
				
				d.scaleSpring = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.scaleSpring:SetWheelInc(0.1)
				d.scaleSpring:SetMaxDecimalPlaces(2)
				l:AddChild(d.scaleSpring)
			end
		l:Pop()

		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Damping=Damping")), LM.GUI.ALIGN_LEFT)

			d.damping = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			d.damping:SetWheelInc(0.1)
			d.damping:SetMaxDecimalPlaces(2)
			l:AddChild(d.damping)
			
			if (MOHO.IsMohoPro()) then
				d.posDamping = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.posDamping:SetWheelInc(0.1)
				d.posDamping:SetMaxDecimalPlaces(2)
				l:AddChild(d.posDamping)
				
				d.scaleDamping = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.scaleDamping:SetWheelInc(0.1)
				d.scaleDamping:SetMaxDecimalPlaces(2)
				l:AddChild(d.scaleDamping)
			end
		l:Pop()

		l:AddPadding(0)

		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Weight=Weight")), LM.GUI.ALIGN_LEFT)
			
			d.weight = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			d.weight:SetWheelInc(0.1)
			d.weight:SetMaxDecimalPlaces(2)
			l:AddChild(d.weight)
			
			if (MOHO.IsMohoPro()) then
				d.posWeight = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.posWeight:SetWheelInc(0.1)
				d.posWeight:SetMaxDecimalPlaces(2)
				l:AddChild(d.posWeight)
				
				d.scaleWeight = LM.GUI.TextControl(0, "00.0000", LM_SelectBone.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
				d.scaleWeight:SetWheelInc(0.1)
				d.scaleWeight:SetMaxDecimalPlaces(2)
				l:AddChild(d.scaleWeight)
			end
		l:Pop()
	l:Pop()

	l:PushH(LM.GUI.ALIGN_RIGHT, 0)
		l:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/SelectBone/Close=Close"), LM.GUI.MSG_CANCEL))
	l:Pop()

	l:Pop()

	return d
end

function LM_SelectBoneDialog:UpdateWidgets(moho)
	if (moho == nil or moho:CurrentTool() ~= "LM_SelectBone") then
		return
	end

	if (self.document and self.layer and self.skel and self.bone) then
		self.angleConstraints:Enable(true)
		if (MOHO.IsMohoPro()) then
			self.targetPopup:Enable(true)
		end
		self.acPopup:Enable(true)
		self.pcPopup:Enable(true)
		self.scPopup:Enable(true)
		self.boneDynamics:Enable(true)

		self.angleConstraints:SetValue(self.bone.fConstraints)
		self.minAngle:SetValue(math.deg(self.bone.fMinConstraint))
		self.maxAngle:SetValue(math.deg(self.bone.fMaxConstraint))
		self.minAngle:Enable(self.bone.fConstraints)
		self.maxAngle:Enable(self.bone.fConstraints)

		local id = self.skel:BoneID(self.bone)

		if (MOHO.IsMohoPro()) then
			self.fixedAngle:Enable(true)
			self.fixedAngle:SetValue(self.bone.fFixedAngle)
			self.squashScaling:Enable(true)
			self.squashScaling:SetValue(self.bone.fScalingMode == 2)
			self.maxStretchScaling:Enable(self.bone.fScalingMode == 2)
			self.maxStretchScaling:SetValue(self.bone.fSquashStretchScaling)
			self.maxAutoScaling:Enable(true)
			self.maxAutoScaling:SetValue(self.bone.fMaxAutoScaling)
			self.arcSolver:Enable(true)
			self.arcSolver:SetValue(self.bone:IsArcSolverEnabled())
			self.ignoredByIK:Enable(true)
			self.ignoredByIK:SetValue(self.bone.fIgnoredByIK)

			MOHO.BuildBoneChoiceMenu(self.targetMenu, self.skel, LM_SelectBone.SELECTCONTROL, id)
			if (self.skel:TargetOfBone(id, self.layerFrame) < 0) then
				self.targetMenu:SetChecked(LM_SelectBone.SELECTCONTROL, true)
			else
				self.targetMenu:SetChecked(LM_SelectBone.SELECTCONTROL + 1 + self.skel:TargetOfBone(id, self.layerFrame), true)
			end
			self.targetPopup:Redraw()
		end

		MOHO.BuildBoneChoiceMenu(self.acMenu, self.skel, LM_SelectBone.SELECTCONTROL, id)
		if (self.bone.fAngleControlParent < 0) then
			self.acMenu:SetChecked(LM_SelectBone.SELECTCONTROL, true)
		else
			self.acMenu:SetChecked(LM_SelectBone.SELECTCONTROL + 1 + self.bone.fAngleControlParent, true)
		end
		self.acPopup:Redraw()

		MOHO.BuildBoneChoiceMenu(self.pcMenu, self.skel, LM_SelectBone.SELECTCONTROL, id)
		if (self.bone.fPosControlParent < 0) then
			self.pcMenu:SetChecked(LM_SelectBone.SELECTCONTROL, true)
		else
			self.pcMenu:SetChecked(LM_SelectBone.SELECTCONTROL + 1 + self.bone.fPosControlParent, true)
		end
		self.pcPopup:Redraw()

		MOHO.BuildBoneChoiceMenu(self.scMenu, self.skel, LM_SelectBone.SELECTCONTROL, id)
		if (self.bone.fScaleControlParent < 0) then
			self.scMenu:SetChecked(LM_SelectBone.SELECTCONTROL, true)
		else
			self.scMenu:SetChecked(LM_SelectBone.SELECTCONTROL + 1 + self.bone.fScaleControlParent, true)
		end
		self.scPopup:Redraw()

		self.angleControl:Enable(self.bone.fAngleControlParent >= 0)
		self.posControlX:Enable(self.bone.fPosControlParent >= 0)
		self.posControlY:Enable(self.bone.fPosControlParent >= 0)
		self.scaleControl:Enable(self.bone.fScaleControlParent >= 0)
		if (MOHO.IsMohoPro()) then
			self.angleControlDelay:Enable(self.bone.fAngleControlParent >= 0)
			self.posControlDelay:Enable(self.bone.fPosControlParent >= 0)
			self.scaleControlDelay:Enable(self.bone.fScaleControlParent >= 0)
		end

		self.angleControl:SetValue(self.bone.fAngleControlScale)
		self.posControlX:SetValue(self.bone.fPosControlScale.x)
		self.posControlY:SetValue(self.bone.fPosControlScale.y)
		self.scaleControl:SetValue(self.bone.fScaleControlScale)
		if (MOHO.IsMohoPro()) then
			self.angleControlDelay:SetValue(self.bone.fAngleControlDelay)
			self.posControlDelay:SetValue(self.bone.fPosControlDelay)
			self.scaleControlDelay:SetValue(self.bone.fScaleControlDelay)
		end

		self.boneDynamics:SetValue(self.bone.fBoneDynamics.value)
		self.angleDynamics:SetValue(self.bone.fAngleDynamics)
		if (MOHO.IsMohoPro()) then
			self.posDynamics:SetValue(self.bone.fPosDynamics)
			self.scaleDynamics:SetValue(self.bone.fScaleDynamics)
		end
		self.windDynamics:SetValue(self.bone.fWindDynamics)

		self.torque:SetValue(self.bone.fAngleTorqueForce)
		self.spring:SetValue(self.bone.fAngleSpringForce)
		self.damping:SetValue(self.bone.fAngleDampingForce)
		self.weight:SetValue(self.bone:AngleWeight())
		self.torque:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
		self.spring:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
		self.damping:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
		self.weight:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)

		if (MOHO.IsMohoPro()) then
			self.posTorque:SetValue(self.bone.fPosTorqueForce)
			self.posSpring:SetValue(self.bone.fPosSpringForce)
			self.posDamping:SetValue(self.bone.fPosDampingForce)
			self.posWeight:SetValue(self.bone:PosWeight())
			self.posTorque:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)
			self.posSpring:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)
			self.posDamping:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)
			self.posWeight:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)

			self.scaleTorque:SetValue(self.bone.fScaleTorqueForce)
			self.scaleSpring:SetValue(self.bone.fScaleSpringForce)
			self.scaleDamping:SetValue(self.bone.fScaleDampingForce)
			self.scaleWeight:SetValue(self.bone:ScaleWeight())
			self.scaleTorque:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
			self.scaleSpring:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
			self.scaleDamping:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
			self.scaleWeight:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
		end

		self.angleDynamics:Enable(self.bone.fBoneDynamics.value)
		if (MOHO.IsMohoPro()) then
			self.posDynamics:Enable(self.bone.fBoneDynamics.value)
			self.scaleDynamics:Enable(self.bone.fBoneDynamics.value)
		end
		self.windDynamics:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
	else
		self.angleConstraints:Enable(false)
		self.minAngle:Enable(false)
		self.maxAngle:Enable(false)

		if (MOHO.IsMohoPro()) then
			self.fixedAngle:Enable(false)
			self.squashScaling:Enable(false)
			self.maxStretchScaling:Enable(false)
			self.maxAutoScaling:Enable(false)
			self.arcSolver:Enable(false)
			self.ignoredByIK:Enable(false)

			self.targetPopup:Enable(false)
			
			self.angleControlDelay:Enable(false)
			self.posControlDelay:Enable(false)
			self.scaleControlDelay:Enable(false)
		end

		self.acPopup:Enable(false)
		self.angleControl:Enable(false)

		self.pcPopup:Enable(false)
		self.posControlX:Enable(false)
		self.posControlY:Enable(false)

		self.scPopup:Enable(false)
		self.scaleControl:Enable(false)

		self.boneDynamics:Enable(false)
		self.angleDynamics:Enable(false)
		if (MOHO.IsMohoPro()) then
			self.posDynamics:Enable(false)
			self.scaleDynamics:Enable(false)
		end
		self.windDynamics:Enable(false)

		self.torque:Enable(false)
		self.spring:Enable(false)
		self.damping:Enable(false)
		self.weight:Enable(false)
		
		if (MOHO.IsMohoPro()) then
			self.posTorque:Enable(false)
			self.posSpring:Enable(false)
			self.posDamping:Enable(false)
			self.posWeight:Enable(false)
			
			self.scaleTorque:Enable(false)
			self.scaleSpring:Enable(false)
			self.scaleDamping:Enable(false)
			self.scaleWeight:Enable(false)
		end
	end
end

function LM_SelectBoneDialog:OnOK()
	self:HandleMessage(LM_SelectBone.DLOG_CHANGE) -- send this final message in case the user is in the middle of editing some value
end

function LM_SelectBoneDialog:HandleMessage(msg)
	if (not (self.document and self.layer and self.skel and self.bone)) then
		return
	end

	if (msg == LM_SelectBone.DLOG_CHANGE) then
		self.document:PrepUndo(self.layer, true)
		self.document:SetDirty()

		for i = 0, self.skel:CountBones() do
			local bone
			-- process the primary selected bone last, so that we only adjust properties that actually changed
			if (i == self.skel:CountBones()) then
				bone = self.bone
			else
				bone = self.skel:Bone(i)
				if (bone == self.bone) then
					bone = nil
				end
			end
			if (bone ~= nil and bone.fSelected) then
				if (self.angleConstraints:Value() ~= self.bone.fConstraints) then
					bone.fConstraints = self.angleConstraints:Value()
				end
				if (not MOHO.FloatEqualToText(math.deg(self.bone.fMinConstraint), self.minAngle)) then
					bone.fMinConstraint = math.rad(self.minAngle:FloatValue())
				end
				if (not MOHO.FloatEqualToText(math.deg(self.bone.fMaxConstraint), self.maxAngle)) then
					bone.fMaxConstraint = math.rad(self.maxAngle:FloatValue())
				end
				if (self.minAngle:IsEnabled() ~= self.bone.fConstraints) then
					self.minAngle:Enable(self.bone.fConstraints)
					self.maxAngle:Enable(self.bone.fConstraints)
				end

				if (MOHO.IsMohoPro()) then
					if (self.fixedAngle:Value() ~= self.bone.fFixedAngle) then
						bone.fFixedAngle = self.fixedAngle:Value()
					end
					if (self.squashScaling:Value() and self.bone.fScalingMode ~= 2) then
						bone.fScalingMode = 2
						self.maxStretchScaling:Enable(self.bone.fScalingMode == 2)
					elseif (not self.squashScaling:Value() and self.bone.fScalingMode ~= 0) then
						bone.fScalingMode = 0
						self.maxStretchScaling:Enable(self.bone.fScalingMode == 2)
					end
					if (not MOHO.FloatEqualToText(self.bone.fSquashStretchScaling, self.maxStretchScaling)) then
						bone.fSquashStretchScaling = self.maxStretchScaling:FloatValue()
						if (bone.fSquashStretchScaling < 0.01) then
							bone.fSquashStretchScaling = 0.01
							self.maxStretchScaling:SetValue(bone.fSquashStretchScaling)
						end
						if (bone.fSquashStretchScaling > 100.0) then
							bone.fSquashStretchScaling = 100.0
							self.maxStretchScaling:SetValue(bone.fSquashStretchScaling)
						end
					end
					if (not MOHO.FloatEqualToText(self.bone.fMaxAutoScaling, self.maxAutoScaling, 0.001)) then
						bone.fMaxAutoScaling = self.maxAutoScaling:FloatValue()
						if (bone.fMaxAutoScaling < 0.999999) then
							bone.fMaxAutoScaling = 1.0
							self.maxAutoScaling:SetValue(bone.fMaxAutoScaling)
						end
					end
					if (self.arcSolver:Value() ~= self.bone:IsArcSolverEnabled()) then
						bone:EnableArcSolver(self.arcSolver:Value())
					end
					if (self.ignoredByIK:Value() ~= self.bone.fIgnoredByIK) then
						bone.fIgnoredByIK = self.ignoredByIK:Value()
					end
				end

				if (not MOHO.FloatEqualToText(self.bone.fAngleControlScale, self.angleControl, 0.001)) then
					bone.fAngleControlScale = self.angleControl:FloatValue()
				end
				if (not MOHO.FloatEqualToText(self.bone.fPosControlScale.x, self.posControlX, 0.001)) then
					bone.fPosControlScale.x = self.posControlX:FloatValue()
				end
				if (not MOHO.FloatEqualToText(self.bone.fPosControlScale.y, self.posControlY, 0.001)) then
					bone.fPosControlScale.y = self.posControlY:FloatValue()
				end
				if (not MOHO.FloatEqualToText(self.bone.fScaleControlScale, self.scaleControl, 0.001)) then
					bone.fScaleControlScale = self.scaleControl:FloatValue()
				end
				if (MOHO.IsMohoPro()) then
					if (not MOHO.FloatEqualToText(self.bone.fAngleControlDelay, self.angleControlDelay)) then
						bone.fAngleControlDelay = self.angleControlDelay:IntValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fPosControlDelay, self.posControlDelay)) then
						bone.fPosControlDelay = self.posControlDelay:IntValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fScaleControlDelay, self.scaleControlDelay)) then
						bone.fScaleControlDelay = self.scaleControlDelay:IntValue()
					end
				end

				if (self.bone.fBoneDynamics.value ~= self.boneDynamics:Value()) then
					bone.fBoneDynamics.value = self.boneDynamics:Value()
					bone.fBoneDynamics:StoreValue()
					self.layer:UpdateCurFrame(true)
					MOHO.NewKeyframe(CHANNEL_BONE_DYNAMICS)
					MOHO.NewKeyframe(CHANNEL_BONE_SEL_DYNAMICS)
				end
				if (self.bone.fAngleDynamics ~= self.angleDynamics:Value()) then
					bone.fAngleDynamics = self.angleDynamics:Value()
					self.windDynamics:Enable(bone.fBoneDynamics.value and bone.fAngleDynamics)
				end
				if (MOHO.IsMohoPro()) then
					if (self.bone.fPosDynamics ~= self.posDynamics:Value()) then
						bone.fPosDynamics = self.posDynamics:Value()
					end
					if (self.bone.fScaleDynamics ~= self.scaleDynamics:Value()) then
						bone.fScaleDynamics = self.scaleDynamics:Value()
					end
				end
				if (self.bone.fWindDynamics ~= self.windDynamics:Value()) then
					bone.fWindDynamics = self.windDynamics:Value()
					local updateDynamicsValues = false
					if (bone.fWindDynamics) then
						if (math.abs(bone.fAngleTorqueForce - 2.0) < 0.001 and math.abs(bone.fAngleSpringForce - 2.0) < 0.001 and math.abs(bone.fAngleDampingForce - 1.0) < 0.001) then
							updateDynamicsValues = true
							bone.fAngleTorqueForce = 0.0
							bone.fAngleSpringForce = 1.0
							bone.fAngleDampingForce = 1.0
						end
					else
						if (math.abs(bone.fAngleTorqueForce - 0.0) < 0.001 and math.abs(bone.fAngleSpringForce - 1.0) < 0.001 and math.abs(bone.fAngleDampingForce - 1.0) < 0.001) then
							updateDynamicsValues = true
							bone.fAngleTorqueForce = 2.0
							bone.fAngleSpringForce = 2.0
							bone.fAngleDampingForce = 1.0
						end
					end
					if (updateDynamicsValues) then
						self.torque:SetValue(bone.fAngleTorqueForce)
						self.spring:SetValue(bone.fAngleSpringForce)
						self.damping:SetValue(bone.fAngleDampingForce)
					end
				else
					if (not MOHO.FloatEqualToText(self.bone.fAngleTorqueForce, self.torque)) then
						bone.fAngleTorqueForce = self.torque:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fAngleSpringForce, self.spring)) then
						bone.fAngleSpringForce = self.spring:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fAngleDampingForce, self.damping)) then
						bone.fAngleDampingForce = self.damping:FloatValue()
					end
				end
				if (not MOHO.FloatEqualToText(self.bone:AngleWeight(), self.weight)) then
					bone:SetAngleWeight(self.weight:FloatValue())
				end
				
				if (MOHO.IsMohoPro()) then
					if (not MOHO.FloatEqualToText(self.bone.fPosTorqueForce, self.posTorque)) then
						bone.fPosTorqueForce = self.posTorque:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fPosSpringForce, self.posSpring)) then
						bone.fPosSpringForce = self.posSpring:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fPosDampingForce, self.posDamping)) then
						bone.fPosDampingForce = self.posDamping:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone:PosWeight(), self.posWeight)) then
						bone:SetPosWeight(self.posWeight:FloatValue())
					end
					
					if (not MOHO.FloatEqualToText(self.bone.fScaleTorqueForce, self.scaleTorque)) then
						bone.fScaleTorqueForce = self.scaleTorque:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fScaleSpringForce, self.scaleSpring)) then
						bone.fScaleSpringForce = self.scaleSpring:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone.fScaleDampingForce, self.scaleDamping)) then
						bone.fScaleDampingForce = self.scaleDamping:FloatValue()
					end
					if (not MOHO.FloatEqualToText(self.bone:ScaleWeight(), self.scaleWeight)) then
						bone:SetScaleWeight(self.scaleWeight:FloatValue())
					end
				end
			end
			
		end

		self.angleDynamics:Enable(self.bone.fBoneDynamics.value)
		if (MOHO.IsMohoPro()) then
			self.posDynamics:Enable(self.bone.fBoneDynamics.value)
			self.scaleDynamics:Enable(self.bone.fBoneDynamics.value)
		end
		self.windDynamics:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)

		self.torque:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
		self.spring:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
		self.damping:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
		self.weight:Enable(self.bone.fBoneDynamics.value and self.bone.fAngleDynamics)
		
		if (MOHO.IsMohoPro()) then
			self.posTorque:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)
			self.posSpring:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)
			self.posDamping:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)
			self.posWeight:Enable(self.bone.fBoneDynamics.value and self.bone.fPosDynamics)
			
			self.scaleTorque:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
			self.scaleSpring:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
			self.scaleDamping:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
			self.scaleWeight:Enable(self.bone.fBoneDynamics.value and self.bone.fScaleDynamics)
		end

		self.layer:UpdateCurFrame()
		MOHO.Redraw()
	elseif (msg >= LM_SelectBone.SELECTCONTROL and msg <= LM_SelectBone.SELECTCONTROL + 1000) then
		self.document:PrepUndo(self.layer, true)
		self.document:SetDirty()

		for i = 0, self.skel:CountBones() do
			local bone
			-- process the primary selected bone last, so that we only adjust properties that actually changed
			if (i == self.skel:CountBones()) then
				bone = self.bone
			else
				bone = self.skel:Bone(i)
				if (bone == self.bone) then
					bone = nil
				end
			end
			if (bone ~= nil and bone.fSelected) then
				local ctrlID = -1
				if (MOHO.IsMohoPro()) then
					ctrlID = self.targetMenu:FirstCheckedMsg() - (LM_SelectBone.SELECTCONTROL + 1)
					if (ctrlID ~= self.bone.fTargetBone:GetValue(self.layerFrame)) then
						if (ctrlID ~= self.skel:BoneID(bone) and ctrlID ~= bone.fTargetBone:GetValue(self.layerFrame)) then
							bone.fTargetBone:SetValue(self.layerFrame, ctrlID)
							MOHO.NewKeyframe(CHANNEL_BONE_TARGET)
							MOHO.NewKeyframe(CHANNEL_BONE_SEL_TARGET)
						end
					end
				end
				ctrlID = self.acMenu:FirstCheckedMsg() - (LM_SelectBone.SELECTCONTROL + 1)
				if (ctrlID ~= self.bone.fAngleControlParent) then
					if (ctrlID ~= self.skel:BoneID(bone)) then
						bone.fAngleControlParent = ctrlID
					end
				end
				ctrlID = self.pcMenu:FirstCheckedMsg() - (LM_SelectBone.SELECTCONTROL + 1)
				if (ctrlID ~= self.bone.fPosControlParent) then
					if (ctrlID ~= self.skel:BoneID(bone)) then
						bone.fPosControlParent = ctrlID
					end
				end
				ctrlID = self.scMenu:FirstCheckedMsg() - (LM_SelectBone.SELECTCONTROL + 1)
				if (ctrlID ~= self.bone.fScaleControlParent) then
					if (ctrlID ~= self.skel:BoneID(bone)) then
						bone.fScaleControlParent = ctrlID
					end
				end
			end
		end

		self.angleControl:Enable(self.bone.fAngleControlParent >= 0)
		self.posControlX:Enable(self.bone.fPosControlParent >= 0)
		self.posControlY:Enable(self.bone.fPosControlParent >= 0)
		self.scaleControl:Enable(self.bone.fScaleControlParent >= 0)
		if (MOHO.IsMohoPro()) then
			self.angleControlDelay:Enable(self.bone.fAngleControlParent >= 0)
			self.posControlDelay:Enable(self.bone.fPosControlParent >= 0)
			self.scaleControlDelay:Enable(self.bone.fScaleControlParent >= 0)
		end

		self.layer:UpdateCurFrame()
		MOHO.Redraw()
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_SelectBone.CHANGE = MOHO.MSG_BASE
LM_SelectBone.DLOG_BEGIN = MOHO.MSG_BASE + 1
LM_SelectBone.DLOG_CHANGE = MOHO.MSG_BASE + 2
LM_SelectBone.LOCK = MOHO.MSG_BASE + 3
LM_SelectBone.LASSO = MOHO.MSG_BASE + 4
LM_SelectBone.LABEL = MOHO.MSG_BASE + 5
LM_SelectBone.SHY = MOHO.MSG_BASE + 6
LM_SelectBone.COL_PLAIN = MOHO.MSG_BASE + 7
LM_SelectBone.COL_RED = MOHO.MSG_BASE + 8
LM_SelectBone.COL_ORANGE = MOHO.MSG_BASE + 9
LM_SelectBone.COL_YELLOW = MOHO.MSG_BASE + 10
LM_SelectBone.COL_GREEN = MOHO.MSG_BASE + 11
LM_SelectBone.COL_BLUE = MOHO.MSG_BASE + 12
LM_SelectBone.COL_PURPLE = MOHO.MSG_BASE + 13
LM_SelectBone.COL_TAN = MOHO.MSG_BASE + 14
LM_SelectBone.COL_PINK = MOHO.MSG_BASE + 15
LM_SelectBone.COL_TURQUOISE = MOHO.MSG_BASE + 16
LM_SelectBone.COL_CADETBLUE = MOHO.MSG_BASE + 17
LM_SelectBone.COL_CORAL = MOHO.MSG_BASE + 18


LM_SelectBone.FLIP_H = MOHO.MSG_BASE + 19
LM_SelectBone.FLIP_V = MOHO.MSG_BASE + 20
LM_SelectBone.LINK_BONES = MOHO.MSG_BASE + 21
LM_SelectBone.CREATE_SMART_BONE = MOHO.MSG_BASE + 22
LM_SelectBone.DELETE_SMART_BONE = MOHO.MSG_BASE + 23
LM_SelectBone.DUMMY = MOHO.MSG_BASE + 24
LM_SelectBone.SELECTITEM = MOHO.MSG_BASE + 25
LM_SelectBone.SELECTCONTROL = MOHO.MSG_BASE + 300

function LM_SelectBone:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/SelectBone/SelectBone=Select Bone"))

	self.dlog = LM_SelectBoneDialog:new()
	self.popup = LM.GUI.PopupDialog(MOHO.Localize("/Scripts/Tool/SelectBone/ConeConstraints=Bone Constraints"), true, self.DLOG_BEGIN)
	self.popup:SetDialog(self.dlog)
	layout:AddChild(self.popup)

	self.popup = LM.GUI.PopupMenu(120, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	self.boneName = LM.GUI.TextControl(0, "Room For a Long Name", self.CHANGE, LM.GUI.FIELD_TEXT)
	self.boneName:SetValue("")
	layout:AddChild(self.boneName)

	self.lockBone = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/LockBone=Lock bone"), self.LOCK)
	layout:AddChild(self.lockBone)

	self.lassoCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/LassoMode=Lasso mode"), self.LASSO)
	layout:AddChild(self.lassoCheck)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/SelectBone/Color=Color:")))

	self.colorMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/SelectBone/BoneColor=BoneColor"))
	self.colorMenu:AddItem(MOHO.Localize("/Scripts/Tool/SelectBone/Purple=Purple"), 0, self.COL_PURPLE)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Blue=Blue"), 0, self.COL_BLUE)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Green=Green"), 0, self.COL_GREEN)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Yellow=Yellow"), 0, self.COL_YELLOW)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Orange=Orange"), 0, self.COL_ORANGE)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Red=Red"), 0, self.COL_RED)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Tan=Tan"), 0, self.COL_TAN)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Pink=Pink"), 0, self.COL_PINK)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Turquoise=Turquoise"), 0, self.COL_TURQUOISE)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/CadetBlue=Cadet Blue"), 0, self.COL_CADETBLUE)
	self.colorMenu:AddItemAlphabetically(MOHO.Localize("/Scripts/Tool/SelectBone/Coral=Coral"), 0, self.COL_CORAL)

	self.colorMenu:InsertItem(0, "", 0, 0)
	self.colorMenu:InsertItem(0, MOHO.Localize("/Scripts/Tool/SelectBone/Plain=Plain"), 0, self.COL_PLAIN)

	self.colorPopup = LM.GUI.PopupMenu(120, true)
	self.colorPopup:SetMenu(self.colorMenu)
	layout:AddChild(self.colorPopup)

	if (MOHO.IsMohoPro()) then
		self.labelCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/ShowLabel=Show label"), self.LABEL)
		layout:AddChild(self.labelCheck)
		self.shyCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/SelectBone/ShyBone=Shy bone"), self.SHY)
		layout:AddChild(self.shyCheck)
	else
		self.labelCheck = nil
		self.shyCheck = nil
	end

	if (MOHO.IsMohoPro()) then
		layout:AddChild(LM.GUI.ImageButton("ScriptResources/flip_bone_h", MOHO.Localize("/Scripts/Tool/SelectBone/EndFlip=End Flip"), false, self.FLIP_H, true))
		layout:AddChild(LM.GUI.ImageButton("ScriptResources/flip_bone_v", MOHO.Localize("/Scripts/Tool/SelectBone/SideFlip=Side Flip"), false, self.FLIP_V, true))
	end

	self.linkBones = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/TransformBone/LinkBones=Link Bones"), self.LINK_BONES)
	layout:AddChild(self.linkBones)

	if (not MOHO.IsMohoPro()) then
		self.createSmartBone = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/TransformBone/CreateSmartBone=Create Smart Bone"), self.CREATE_SMART_BONE)
		layout:AddChild(self.createSmartBone)

		self.deleteSmartBone = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/TransformBone/DeleteSmartBone=Delete Smart Bone"), self.DELETE_SMART_BONE)
		layout:AddChild(self.deleteSmartBone)
	end
end

function LM_SelectBone:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_SelectBone") then
		return
	end

	local skel = moho:Skeleton()
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
		end
		if (skel == nil) then
			return
		end
	end

	local selID = skel:SelectedBoneID()

	MOHO.BuildBoneMenu(self.menu, skel, self.SELECTITEM, self.DUMMY)

	if (selID >= 0) then
		local bone = skel:Bone(selID)
		self.popup:Enable(true)
		self.boneName:Enable(true)
		self.boneName:SetValue(bone:Name())
		self.dlog.bone = bone
		self.lockBone:Enable(bone.fParent >= 0)
		self.lockBone:SetValue(bone.fIKLock.value)
		if (self.labelCheck ~= nil) then
			self.labelCheck:Enable(true)
		end
		if (self.shyCheck ~= nil) then
			self.shyCheck:Enable(true)
		end
	else
		self.boneName:SetValue("")
		self.popup:Enable(true)
		self.boneName:Enable(false)
		self.dlog.bone = nil
		self.lockBone:Enable(false)
		self.lockBone:SetValue(false)
		if (self.labelCheck ~= nil) then
			self.labelCheck:Enable(false)
		end
		if (self.shyCheck ~= nil) then
			self.shyCheck:Enable(false)
		end
	end

	self.lassoCheck:SetValue(self.lassoMode)
	
	if (moho:ParentSkeleton() ~= nil) then
		self.linkBones:Enable(true)
	else
		self.linkBones:Enable(false)
	end

	if (self.createSmartBone) then
		local isMainline = (moho.document:CurrentDocAction() == "")
		local actionExists = false
		if (selID >= 0) then
			local bone = skel:Bone(selID)

			if (moho.layer:HasAction(bone:Name())) then
				actionExists = true
				self.createSmartBone:Enable(true)
				self.deleteSmartBone:Enable(true)
			else
				self.createSmartBone:Enable(not isMainline or not moho:HasMaximumSmartBones())
				self.deleteSmartBone:Enable(false)
			end
		else
			self.createSmartBone:Enable(not isMainline)
			self.deleteSmartBone:Enable(not isMainline)
		end
		if (isMainline) then
			if (actionExists) then
				self.createSmartBone:SetLabel(MOHO.Localize("/Scripts/Tool/TransformBone/EditSmartBone=Edit Smart Bone"), false)
			else
				self.createSmartBone:SetLabel(MOHO.Localize("/Scripts/Tool/TransformBone/CreateSmartBone=Create Smart Bone"), false)
			end
		else
			self.createSmartBone:SetLabel(MOHO.Localize("/Scripts/Tool/TransformBone/Mainline=Mainline"), false)
		end
	end

	self.colorMenu:UncheckAll()
	self.colorMenu:SetChecked(self.COL_PLAIN, true)
	if (self.labelCheck ~= nil) then
		self.labelCheck:SetValue(false)
	end
	if (self.shyCheck ~= nil) then
		self.shyCheck:SetValue(false)
	end
	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)
		if (bone.fSelected) then
			local tags = bone:Tags()
			if (tags == 0) then
			else
				self.colorMenu:UncheckAll()
			end
			if (tags == 1) then
				self.colorMenu:SetChecked(self.COL_RED, true)
			elseif (tags == 2) then
				self.colorMenu:SetChecked(self.COL_ORANGE, true)
			elseif (tags == 3) then
				self.colorMenu:SetChecked(self.COL_YELLOW, true)
			elseif (tags == 4) then
				self.colorMenu:SetChecked(self.COL_GREEN, true)
			elseif (tags == 5) then
				self.colorMenu:SetChecked(self.COL_BLUE, true)
			elseif (tags == 6) then
				self.colorMenu:SetChecked(self.COL_PURPLE, true)
			elseif (tags == 7) then
				self.colorMenu:SetChecked(self.COL_TAN, true)
			elseif (tags == 8) then
				self.colorMenu:SetChecked(self.COL_PINK, true)
			elseif (tags == 9) then
				self.colorMenu:SetChecked(self.COL_TURQUOISE, true)
			elseif (tags == 10) then
				self.colorMenu:SetChecked(self.COL_CADETBLUE, true)
			elseif (tags == 11) then
				self.colorMenu:SetChecked(self.COL_CORAL, true)
			end
			
			if (self.labelCheck ~= nil) then
				if (bone:IsLabelShowing()) then
					self.labelCheck:SetValue(true)
				end
			end
			if (self.shyCheck ~= nil) then
				if (bone.fShy) then
					self.shyCheck:SetValue(true)
				end
			end
			
			break
		end
	end
	self.colorPopup:Enable(skel:SelectedBoneID() >= 0)
	self.colorPopup:Redraw()

	self.dlog.document = moho.document
	self.dlog.layer = moho.layer
	self.dlog.layerFrame = moho.layerFrame
	self.dlog.skel = skel
	self.dlog:UpdateWidgets(moho)
end

function LM_SelectBone:HandleMessage(moho, view, msg)
	local skel = moho:Skeleton()
	local layer = moho.layer
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
		end
		if (skel == nil) then
			return
		end
		layer = moho.layer:ControllingBoneLayer()
	end
	
	local selID = skel:SelectedBoneID()

	if (msg == self.CHANGE) then
		if (skel:SelectedBoneID() >= 0) then
			moho.document:PrepUndo(layer, true)
			moho.document:SetDirty()
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected) then
					bone:SetName(self.boneName:Value())
					skel:MakeBoneNameUnique(i)
				end
			end
			moho:UpdateUI()
		end
	elseif (msg == self.LOCK) then
		if (skel:SelectedBoneID() >= 0) then
			local lockChange = false
			moho.document:PrepUndo(layer, true)
			moho.document:SetDirty()
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected and bone.fParent >= 0) then
					if (self.lockBone:Value()) then
						skel:LockBone(i, moho.layerFrame)
					else
						skel:UnlockBone(i, moho.layerFrame)
					end
					lockChange = true
				end
			end
			moho.layer:UpdateCurFrame(true)
			if (lockChange) then
				moho:NewKeyframe(CHANNEL_BONE)
				moho:NewKeyframe(CHANNEL_BONE_LOCK)
			end
		end
	elseif (msg == self.LASSO) then
		self.lassoMode = self.lassoCheck:Value()
	elseif (msg >= self.COL_PLAIN and msg <= self.COL_CORAL) then
		local tag = 0
		if (msg == self.COL_RED) then
			tag = 1
		elseif (msg == self.COL_ORANGE) then
			tag = 2
		elseif (msg == self.COL_YELLOW) then
			tag = 3
		elseif (msg == self.COL_GREEN) then
			tag = 4
		elseif (msg == self.COL_BLUE) then
			tag = 5
		elseif (msg == self.COL_PURPLE) then
			tag = 6
		elseif (msg == self.COL_TAN) then
			tag = 7
		elseif (msg == self.COL_PINK) then
			tag = 8
		elseif (msg == self.COL_TURQUOISE) then
			tag = 9
		elseif (msg == self.COL_CADETBLUE) then
			tag = 10
		elseif (msg == self.COL_CORAL) then
			tag = 11
		end
		local selBoneCount = 0
		for i = 0, skel:CountBones() - 1 do
			local bone = skel:Bone(i)
			if (bone.fSelected) then
				selBoneCount = selBoneCount + 1
			end
		end
		if (selBoneCount > 0) then
			moho.document:PrepUndo(layer, true)
			moho.document:SetDirty()
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected) then
					bone:SetTags(tag)
				end
			end
			moho.layer:UpdateCurFrame(true)
		end
		moho:UpdateUI()
	elseif (msg == self.LABEL) then
		if (self.labelCheck ~= nil) then
			if (skel:SelectedBoneID() >= 0) then
				moho.document:PrepUndo(layer, true)
				moho.document:SetDirty()
				if (self.labelCheck:Value()) then
					-- if bone labels are not showing, then turn them on now
					layer:SetQualityFlags(MOHO.setbit(layer:QualityFlags(), MOHO.LDQ_LABELS))
					view:SetQualityFlags(MOHO.setbit(view:QualityFlags(), MOHO.LDQ_LABELS))
				end
				for i = 0, skel:CountBones() - 1 do
					local bone = skel:Bone(i)
					if (bone.fSelected) then
						bone:ShowLabel(self.labelCheck:Value())
					end
				end
			end
		end
	elseif (msg == self.SHY) then
		if (self.shyCheck ~= nil) then
			if (skel:SelectedBoneID() >= 0) then
				moho.document:PrepUndo(layer, true)
				moho.document:SetDirty()
				for i = 0, skel:CountBones() - 1 do
					local bone = skel:Bone(i)
					if (bone.fSelected) then
						bone.fShy = self.shyCheck:Value()
						bone.fHidden = bone.fShy
					end
				end
			end
		end
	elseif (msg == self.FLIP_H) then
		LM_TransformBone:FlipBones(moho, skel, true)
	elseif (msg == self.FLIP_V) then
		LM_TransformBone:FlipBones(moho, skel, false)
	elseif (msg == self.LINK_BONES) then
		local parentSkel = moho:ParentSkeleton()
		if (moho.layer ~= nil and parentSkel ~= nil) then
			moho.document:PrepMultiUndo(true)
			moho.document:SetDirty()
			for selID = 0, moho.document:CountSelectedLayers() - 1 do
				local subLayer = moho.document:GetSelectedLayer(selID)
				subLayer:ClearFlexiBoneSubset()
				for i = 0, parentSkel:CountBones() - 1 do
					if (parentSkel:Bone(i).fSelected) then
						subLayer:AddToFlexiBoneSubset(i)
					end
				end
				if (subLayer:LayerType() == MOHO.LT_IMAGE) then
					subLayer:SetLayerParentBone(-3)
				end
			end
		end
	elseif (msg == self.CREATE_SMART_BONE) then
		local switchedToAction = false
		if (selID >= 0) then
			local bone = skel:Bone(selID)
			if (moho.document:CurrentDocAction() == "") then
				if (not layer:HasAction(bone:Name())) then
					moho.document:PrepUndo(layer, true)
					moho.document:SetDirty()
				end
				self.savedMainlineFrame = moho.frame
				moho:SetCurFrame(moho.frame, false) -- make sure no temporary changes are in place, like the manipulate bones tool
				moho.document:SetCurrentDocAction(bone:Name())
				layer:ActivateAction(bone:Name())
				moho:SetCurFrame(1)
				switchedToAction = true
			end
		end
		if (not switchedToAction) then
			moho:SetCurFrame(moho.frame, false) -- make sure no temporary changes are in place, like the manipulate bones tool
			moho.document:SetCurrentDocAction("")
			layer:ActivateAction("")
			moho:SetCurFrame(self.savedMainlineFrame)
		end
		moho:UpdateUI()
	elseif (msg == self.DELETE_SMART_BONE) then
		if (moho.document:CurrentDocAction() == "") then
			self.savedMainlineFrame = moho.frame
		end
		if (selID >= 0) then
			local bone = skel:Bone(selID)
			if (layer:HasAction(bone:Name())) then
				moho.document:PrepUndo(layer, true)
				moho.document:SetDirty()
				moho.document:SetCurrentDocAction("")
				layer:ActivateAction("")
				moho:SetCurFrame(self.savedMainlineFrame)
				layer:DeleteAction(bone:Name())
				moho:UpdateUI()
			end
		end
	elseif (msg == self.DLOG_BEGIN) then
		self.dlog.document = moho.document
		self.dlog.layer = layer
		self.dlog.layerFrame = moho.layerFrame
		self.dlog.skel = skel
		if (skel:SelectedBoneID() >= 0) then
			self.dlog.bone = skel:Bone(skel:SelectedBoneID())
		else
			self.dlog.bone = nil
		end
	--elseif (msg == self.DLOG_CHANGE) then
		-- Nothing really happens here - it is a message that came from the popup dialog.
		-- However, the important thing is that this message then flows back into the Moho app, forcing a redraw.
	elseif (msg >= self.SELECTITEM and msg < self.SELECTCONTROL) then
		for i = 0, skel:CountBones() - 1 do
			skel:Bone(i).fSelected = (i == msg - self.SELECTITEM)
		end
		moho:UpdateBonePointSelection()
		moho:UpdateUI()
	end
end
