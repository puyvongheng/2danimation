-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_BoneGroups"

-- **************************************************
-- General information about this script
-- **************************************************

LM_BoneGroups = {}

function LM_BoneGroups:Name()
	return "Vitruvian Bones"
end

function LM_BoneGroups:Version()
	return "13.5"
end

function LM_BoneGroups:Description()
	return MOHO.Localize("/Scripts/Tool/BoneGroups/Description=Click to select a bone (hold <shift> or <ctrl/cmd> to select more than one bone). Use Alt+D or Alt+C to cycle through Vitruvian bones")
end

function LM_BoneGroups:Creator()
	return "Lost Marble LLC"
end

function LM_BoneGroups:UILabel()
	return(MOHO.Localize("/Scripts/Tool/BoneGroups/VitruvianBones=Vitruvian Bones"))
end

function LM_BoneGroups:LoadPrefs(prefs)
	-- self.lassoMode = prefs:GetBool("LM_BoneGroups.lassoMode", false)
end

function LM_BoneGroups:SavePrefs(prefs)
	-- prefs:SetBool("LM_BoneGroups.lassoMode", self.lassoMode)
end

function LM_BoneGroups:ResetPrefs()
	-- self.lassoMode = false
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_BoneGroups.selBoneID = -1

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_BoneGroups:ShouldUseParentSkeleton(moho)
	if (not moho.layer:IsBoneType()) then
		return true
	end
	return false
end

function LM_BoneGroups:IsEnabled(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
		end
		if (skel == nil) then
			return false
		end
	end
	if (skel:CountBones() < 1) then
		return false
	end
	return true
end

function LM_BoneGroups:IsRelevant(moho)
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

function LM_BoneGroups:OnMouseDown(moho, mouseEvent)
	LM_SelectBone:OnMouseDown(moho, mouseEvent)
end

function LM_BoneGroups:OnMouseMoved(moho, mouseEvent)
	LM_SelectBone:OnMouseMoved(moho, mouseEvent)
end

function LM_BoneGroups:OnMouseUp(moho, mouseEvent)
	LM_SelectBone:OnMouseUp(moho, mouseEvent)
end

function LM_BoneGroups:OnKeyDown(moho, keyEvent)
	LM_SelectBone:OnKeyDown(moho, keyEvent)
end

function LM_BoneGroups:DrawMe(moho, view)
	LM_SelectBone:DrawMe(moho, view)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_BoneGroups.CREATE = MOHO.MSG_BASE
LM_BoneGroups.DELETE = MOHO.MSG_BASE + 1
LM_BoneGroups.RENAME = MOHO.MSG_BASE + 2
LM_BoneGroups.DUMMY = MOHO.MSG_BASE + 3
LM_BoneGroups.ADD = MOHO.MSG_BASE + 4
LM_BoneGroups.REMOVE = MOHO.MSG_BASE + 5
LM_BoneGroups.ENABLE = MOHO.MSG_BASE + 6
LM_BoneGroups.SELECTGROUP = MOHO.MSG_BASE + 100
LM_BoneGroups.SELECTBONE = MOHO.MSG_BASE + 1100 -- extremely unlikely to have anything close to 1000 groups

function LM_BoneGroups:BuildGroupMenu(menu, skel, baseMsg, dummyMsg)
	menu:RemoveAllItems()
	if (skel:CountGroups() == 0) then
		menu:AddItem(MOHO.Localize("/Scripts/Utility/None=<None>"), 0, dummyMsg)
		menu:SetEnabled(dummyMsg, false)
	else
		for i = 0, skel:CountGroups() - 1 do
			menu:AddItem(skel:Group(i):Name(), 0, baseMsg + i)
		end
	end
end

function LM_BoneGroups:BuildBoneMenu(menu, skel, group, baseMsg, dummyMsg)
	menu:RemoveAllItems()
	for i = 0, group:CountBones() - 1 do
		local bone = group:Bone(i)
		if (bone ~= nil) then
			menu:AddItem(bone:Name(), 0, baseMsg + i)
			if (group:ActiveBone() == bone) then
				menu:SetChecked(baseMsg + i, true)
			end
		end
	end
end

function LM_BoneGroups:DoLayout(moho, layout)
	self.groupMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/BoneGroups/VitruvianGroup=Vitruvian Group"))

	self.groupPopup = LM.GUI.PopupMenu(175, false)
	self.groupPopup:SetMenu(self.groupMenu)
	layout:AddChild(self.groupPopup)

	if (MOHO.IsMohoPro()) then
		self.groupName = LM.GUI.TextControl(0, "Room For a Big Long Name", self.RENAME, LM.GUI.FIELD_TEXT)
		self.groupName:SetValue("")
		layout:AddChild(self.groupName)

		self.createBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/BoneGroups/Group=Group"), self.CREATE)
		layout:AddChild(self.createBut)
		self.deleteBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/BoneGroups/Ungroup=Ungroup"), self.DELETE)
		layout:AddChild(self.deleteBut)
	else
		self.groupName = nil
		self.createBut = nil
		self.deleteBut = nil
	end

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/BoneGroups/ActiveBoneLabel=Active Bone:")))

	self.boneMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/BoneGroups/ActiveBone=Active Bone"))

	self.bonePopup = LM.GUI.PopupMenu(128, true)
	self.bonePopup:SetMenu(self.boneMenu)
	layout:AddChild(self.bonePopup)

	if (MOHO.IsMohoPro()) then
		self.addBut = LM.GUI.ShortButton("+", self.ADD)
		self.addBut:SetToolTip(MOHO.Localize("/Scripts/Tool/BoneGroups/AddToVitruvianGroup=Add To Vitruvian Group"))
		layout:AddChild(self.addBut)

		self.removeBut = LM.GUI.ShortButton("-", self.REMOVE)
		self.removeBut:SetToolTip(MOHO.Localize("/Scripts/Tool/BoneGroups/RemoveFromVitruvianGroup=Remove From Vitruvian Group"))
		layout:AddChild(self.removeBut)

		self.enableBut = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/BoneGroups/Enabled=Enabled"), self.ENABLE)
		layout:AddChild(self.enableBut)
	else
		self.addBut = nil
		self.removeBut = nil
		self.enableBut = nil
	end
end

function LM_BoneGroups:UpdateWidgets(moho)
	local skel = moho:Skeleton()
	if (skel == nil) then
		if (self:ShouldUseParentSkeleton(moho)) then
			skel = moho:ParentSkeleton()
		end
		if (skel == nil) then
			return
		end
	end

	self:BuildGroupMenu(self.groupMenu, skel, self.SELECTGROUP, self.DUMMY)

	self.groupPopup:Enable(skel:CountGroups() > 0)

	local selGroup = skel:FirstSelectedGroup()
	if (selGroup == nil) then
		if (self.groupName ~= nil) then
			self.groupName:SetValue("")
			self.groupName:Enable(false)
		end
		if (self.deleteBut ~= nil) then
			self.deleteBut:Enable(false)
		end
		if (self.enableBut ~= nil) then
			self.enableBut:Enable(false)
			self.enableBut:SetValue(false)
		end
		self.bonePopup:Enable(false)
		self.boneMenu:RemoveAllItems()
		self.boneMenu:AddItem(MOHO.Localize("/Scripts/Utility/None=<None>"), 0, self.DUMMY)
		self.boneMenu:SetChecked(self.DUMMY, true)
	else
		if (self.groupName ~= nil) then
			self.groupName:SetValue(selGroup:Name())
			self.groupName:Enable(true)
		end
		if (self.deleteBut ~= nil) then
			self.deleteBut:Enable(true)
		end
		if (self.enableBut ~= nil) then
			self.enableBut:Enable(true)
			self.enableBut:SetValue(selGroup.fEnabled)
		end
		self.bonePopup:Enable(true)
		self:BuildBoneMenu(self.boneMenu, skel, selGroup, self.SELECTBONE, self.DUMMY)
	end
	self.bonePopup:Redraw()

	if (MOHO.IsMohoPro()) then
		local selGroupCount = 0
		if (selGroup ~= nil) then
			selGroupCount = 1
		end
		local canCreate = false
		local canAdd = false
		local canRemove = false
		local numSelBones = 0
		for i = 0, skel:CountBones() - 1 do
			local bone = skel:Bone(i)
			if (bone.fSelected) then
				numSelBones = numSelBones + 1
				if (skel:IsBoneInAGroup(i)) then
					canRemove = true
					if (skel:GroupForBone(i, false) ~= selGroup) then
						selGroupCount = selGroupCount + 1
					end
				else
					canCreate = true
				end
			end
		end
		if (numSelBones < 2 or selGroupCount > 1) then
			canCreate = false
		end
		if (canCreate and canRemove) then
			canAdd = true
		end

		self.createBut:Enable(canCreate)
		self.addBut:Enable(canAdd)
		self.removeBut:Enable(canRemove)
	end
end

function LM_BoneGroups:HandleMessage(moho, view, msg)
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

	if (msg == self.CREATE or msg == self.ADD) then
		if (skel:SelectedBoneID() >= 0) then
			skel:MarkGroupVisibilityUnknown()
			moho.document:PrepUndo(layer, true)
			moho.document:SetDirty()
			local group = skel:FirstSelectedGroup()
			local newGroup = false
			if (group == nil) then
				newGroup = true
				group = skel:AddGroup(moho.layerFrame)
				local name = MOHO.Localize("/Scripts/Tool/BoneGroups/Group=Group")
				name = name .. " " .. skel:CountGroups()
				group:SetName(name)
			end
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected and (skel:GroupForBone(i, false) == nil) and (skel:GroupForBone(i, true) ~= group)) then
					group:AddBone(i)
					if (group:CountBones() > 1) then
						bone.fSelected = false -- only one bone in the new group should be active
					end
				end
			end
			if (newGroup) then
				group.fActiveBone:SetValue(moho.layerFrame, 0)
			end
			moho:UpdateUI()
		end
	elseif (msg == self.DELETE) then
		local selGroup = skel:FirstSelectedGroup()
		if (selGroup ~= nil) then
			skel:MarkGroupVisibilityUnknown()
			moho.document:PrepUndo(layer, true)
			moho.document:SetDirty()
			skel:DeleteGroup(selGroup)
			skel:SelectNone()
			moho:UpdateUI()
		end
	elseif (msg == self.REMOVE) then
		local didUndo = false
		if (skel:SelectedBoneID() >= 0) then
			for i = 0, skel:CountBones() - 1 do
				local bone = skel:Bone(i)
				if (bone.fSelected) then
					local group = skel:GroupForBone(i, false)
					if (group ~= nil) then
						if (not didUndo) then
							moho.document:PrepUndo(layer, true)
							moho.document:SetDirty()
							didUndo = true
						end
						group:RemoveBone(i)
						moho:UpdateUI()
					end
				end
			end
		end
	elseif (msg == self.RENAME) then
		local selGroup = skel:FirstSelectedGroup()
		if (selGroup ~= nil) then
			moho.document:PrepUndo(layer, true)
			moho.document:SetDirty()
			selGroup:SetName(self.groupName:Value())
			moho:UpdateUI()
		end
	elseif (msg == self.ENABLE) then
		local selGroup = skel:FirstSelectedGroup()
		if (selGroup ~= nil) then
			moho.document:PrepUndo(layer, true)
			moho.document:SetDirty()
			selGroup.fEnabled = self.enableBut:Value()
			if (selGroup.fEnabled) then
				skel:SelectNone()
				local bone = selGroup:ActiveBone()
				if (bone ~= nil) then
					bone.fSelected = true
				end
			end
			skel:MarkGroupVisibilityUnknown()
			moho:UpdateUI()
		end
	elseif (msg >= self.SELECTGROUP and msg < self.SELECTBONE) then
		local i = msg - self.SELECTGROUP
		skel:SelectNone()
		local group = skel:Group(i)
		if (group ~= nil) then
			local bone = group:ActiveBone()
			if (bone ~= nil) then
				bone.fSelected = true
			end
		end
		moho:UpdateUI()
	elseif (msg >= self.SELECTBONE) then
		local selGroup = skel:FirstSelectedGroup()
		if (selGroup ~= nil) then
			local bone = selGroup:Bone(msg - self.SELECTBONE)
			if (bone ~= nil) then
				moho.document:PrepUndo(layer, true)
				moho.document:SetDirty()
				selGroup.fActiveBone:SetValue(moho.layerFrame, msg - self.SELECTBONE)
				skel:MarkGroupVisibilityUnknown()
				skel:SelectNone()
				bone.fSelected = true
				moho:UpdateUI()
				moho:SetCurFrame(moho.frame) -- trigger an update of all the bones
				view:DrawMe()
			end
		end
	end
end
