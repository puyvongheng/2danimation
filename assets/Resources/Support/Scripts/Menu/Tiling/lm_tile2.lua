-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Tile2"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Tile2 = {}

LM_Tile2.BASE_STR = 2450

function LM_Tile2:Name()
	return "Repeat Tiles"
end

function LM_Tile2:Version()
	return "9.5"
end

function LM_Tile2:Description()
	return MOHO.Localize("/Scripts/Menu/Tile2/Description=Generates repeating tiles.")
end

function LM_Tile2:Creator()
	return "Lost Marble LLC"
end

function LM_Tile2:UILabel()
	return(MOHO.Localize("/Scripts/Menu/Tile2/RepeatTiles=Repeat Tiles..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Tile2.numPoints = 5
LM_Tile2.radius = 0.5
LM_Tile2.xDelay = 0
LM_Tile2.yDelay = 0
LM_Tile2.byReference = true

-- **************************************************
-- Tile dialog
-- **************************************************

local LM_Tile2Dialog = {}

LM_Tile2Dialog.UPDATE = MOHO.MSG_BASE

function LM_Tile2Dialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/Tile2/Title=Repeat Tiles"), LM_Tile2Dialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/Tile2/XDelay=X delay (frames)")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/Tile2/YDelay=Y delay (frames)")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.xDelay = LM.GUI.TextControl(0, "00000", LM_Tile2Dialog.UPDATE, LM.GUI.FIELD_UINT)
			l:AddChild(d.xDelay)
			d.yDelay = LM.GUI.TextControl(0, "00000", LM_Tile2Dialog.UPDATE, LM.GUI.FIELD_UINT)
			l:AddChild(d.yDelay)
		l:Pop()
	l:Pop()

	return d
end

function LM_Tile2Dialog:UpdateWidgets()
	self.xDelay:SetValue(LM_Tile2.xDelay)
	self.yDelay:SetValue(LM_Tile2.yDelay)
	--self:UpdatePreview()
end

function LM_Tile2Dialog:OnValidate()
	local b = true
	if (not self:Validate(self.xDelay, 0, 1000)) then
		b = false
	end
	if (not self:Validate(self.yDelay, 0, 1000)) then
		b = false
	end
	return b
end

function LM_Tile2Dialog:HandleMessage(what)
	if (what == self.UPDATE) then
		--self:UpdatePreview()
	end
end

function LM_Tile2Dialog:OnOK()
	LM_Tile2.xDelay = self.xDelay:IntValue()
	LM_Tile2.yDelay = self.yDelay:IntValue()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Tile2:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	if (not moho.layer:Metadata():HasKey("lm_tile_mode")) then
		return false
	end
	return true
end

function LM_Tile2:Run(moho)
	local dlog = LM_Tile2Dialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:SetDirty()
	moho.document:PrepUndo(nil)

	local tileMode = moho.layer:Metadata():GetInt("lm_tile_mode")
	local radius = moho.layer:Metadata():GetFloat("lm_tile_radius")

	local firstTile = moho.layer

	local group = moho:LayerAsGroup(moho:CreateNewLayer(MOHO.LT_GROUP, false))
	group:SetName(MOHO.Localize("/Scripts/Menu/Tile2/GroupName=Tile Set"))
	moho:PlaceLayerInGroup(firstTile, group, true, false)
	moho:LayerAsGroup(firstTile):Expand(false)
	
	local baseY = 1
	local baseX = -moho.document:AspectRatio()
	local offset = LM.Vector3:new_local()
	local scale = firstTile.fScale:GetValue(0)
	scale = (scale.x + scale.y) / 2
	firstTile.fFlipH:SetValue(0, false)
	firstTile.fFlipV:SetValue(0, false)
	firstTile.fRotationZ:SetValue(0, 0)
	offset:Set(baseX, baseY, 0)

	if (tileMode == 0 or tileMode == 1) then
		if (tileMode == 1) then
			local triangleGroup = moho:LayerAsGroup(moho:CreateNewLayer(MOHO.LT_GROUP, false))
			triangleGroup:SetName(MOHO.Localize("/Scripts/Menu/Tile2/Triangle=Triangle"))
			moho:PlaceLayerInGroup(triangleGroup, group, true, false)
			triangleGroup = moho:LayerAsGroup(triangleGroup)
			triangleGroup:Expand(false)
			moho:PlaceLayerInGroup(firstTile, triangleGroup, true, false)
			triangleGroup.fScale:SetValue(0, firstTile.fScale:GetValue(0))
			firstTile.fTranslation:SetValue(0, LM.Vector3:new_local())
			firstTile.fRotationZ:SetValue(0, 0)
			local scaleVal = LM.Vector3:new_local()
			scaleVal:Set(1, 1, 1)
			firstTile.fScale:SetValue(0, scaleVal)
			firstTile = moho:DuplicateLayer(firstTile, self.byReference)
			firstTile.fFlipH:SetValue(0, true)
			firstTile = triangleGroup
		end

		firstTile.fTranslation:SetValue(0, offset)

		local halfHeight = radius * math.sin(math.rad(30))
		local height = radius + halfHeight
		local edgeLength = radius * math.cos(math.rad(30)) * 2
		local prevTile = firstTile
		local angle = 0
		halfHeight = halfHeight * scale
		height = height * scale
		edgeLength = edgeLength * scale
		for row = 0, 500 do
			if (row > 0) then
				local layer = moho:DuplicateLayer(prevTile, self.byReference)
				if (tileMode == 1) then
					local tileGroup = moho:LayerAsGroup(layer)
					tileGroup:Layer(1).fFlipH:SetValue(0, true)
				end
				offset.x = 0
				if (row % 2 == 1) then
					layer.fFlipH:SetValue(0, true)
					layer.fFlipV:SetValue(0, false)
					offset.y = halfHeight
					angle = 180
				else
					layer.fFlipH:SetValue(0, false)
					layer.fFlipV:SetValue(0, false)
					offset.y = 0
					angle = 0
				end
				offset.y = offset.y - height * row
				offset.x = offset.x + baseX
				offset.y = offset.y + baseY
				layer.fRotationZ:SetValue(0, math.rad(angle))
				layer.fTranslation:SetValue(0, offset)
				layer:SetTimingOffset(LM.Round(( (self.xDelay * (offset.x - baseX) / (baseX * 2)) + (self.yDelay * (offset.y - baseY) / (baseY * 2)) ) / 1))
				prevTile = layer
			end
			for col = 1, 500 do
				local layer = moho:DuplicateLayer(prevTile, self.byReference)
				if (tileMode == 1) then
					local tileGroup = moho:LayerAsGroup(layer)
					tileGroup:Layer(1).fFlipH:SetValue(0, true)
				end
				local flip = (col % 2 == 1)
				if (row % 2 == 1) then
					flip = not flip
				end
				offset.x = col * edgeLength / 2
				if (flip) then
					layer.fFlipH:SetValue(0, true)
					layer.fFlipV:SetValue(0, false)
					offset.y = halfHeight
					if (row % 2 == 1) then
						angle = ((col - 1) % 6) * 60 - 120
					else
						angle = (col % 6) * 60
					end
				else
					layer.fFlipH:SetValue(0, false)
					layer.fFlipV:SetValue(0, false)
					offset.y = 0
					angle = 0
					if (row % 2 == 1) then
						if (col % 6 == 1) then
							angle = 180 - 60
						elseif (col % 6 == 3) then
							angle = 180 - 180
						elseif (col % 6 == 5) then
							angle = 180 + 60
						end
					else
						if (col % 6 == 2) then
							angle = 180 + 60
						elseif (col % 6 == 4) then
							angle = 180 - 60
						end
					end
				end
				offset.y = offset.y - height * row
				offset.x = offset.x + baseX
				offset.y = offset.y + baseY
				layer.fRotationZ:SetValue(0, math.rad(angle))
				layer.fTranslation:SetValue(0, offset)
				layer:SetTimingOffset(LM.Round(( (self.xDelay * (offset.x - baseX) / (baseX * 2)) + (self.yDelay * (offset.y - baseY) / (baseY * 2)) ) / 1))
				--print(layer:Name() .. layer:TimingOffset() .. offset.x .. offset.y)
				prevTile = layer
				if (offset.x > -baseX) then
					break
				end
			end -- col
			if (offset.y < -baseY) then
				break
			end
		end -- row
	elseif (tileMode == 2 or tileMode == 3) then
		firstTile.fTranslation:SetValue(0, offset)
		
		local edgeLengthX = radius * 2
		local edgeLengthY = edgeLengthX
		local prevTile = firstTile
		edgeLengthX = edgeLengthX * scale
		edgeLengthY = edgeLengthY * scale
		if (tileMode == 3) then
			edgeLengthX = edgeLengthX * (1 + math.sqrt(5)) / 2
		end
		for row = 0, 500 do
			if (row > 0) then
				local layer = moho:DuplicateLayer(prevTile, self.byReference)
				offset.x = 0
				offset.y = -row * edgeLengthY
				if (row % 2 == 1) then
					layer.fFlipH:SetValue(0, false)
					layer.fFlipV:SetValue(0, true)
				else
					layer.fFlipH:SetValue(0, false)
					layer.fFlipV:SetValue(0, false)
				end
				offset.x = offset.x + baseX
				offset.y = offset.y + baseY
				layer.fRotationZ:SetValue(0, 0)
				layer.fTranslation:SetValue(0, offset)
				layer:SetTimingOffset(LM.Round(( (self.xDelay * (offset.x - baseX) / (baseX * 2)) + (self.yDelay * (offset.y - baseY) / (baseY * 2)) ) / 1))
				prevTile = layer
			end
			for col = 1, 500 do
				local layer = moho:DuplicateLayer(prevTile, self.byReference)
				offset.x = col * edgeLengthX
				offset.y = -row * edgeLengthY
				if (col % 2 == 1) then
					layer.fFlipH:SetValue(0, true)
				else
					layer.fFlipH:SetValue(0, false)
				end
				if (row % 2 == 1) then
					layer.fFlipV:SetValue(0, true)
				else
					layer.fFlipV:SetValue(0, false)
				end
				offset.x = offset.x + baseX
				offset.y = offset.y + baseY
				layer.fRotationZ:SetValue(0, 0)
				layer.fTranslation:SetValue(0, offset)
				layer:SetTimingOffset(LM.Round(( (self.xDelay * (offset.x - baseX) / (baseX * 2)) + (self.yDelay * (offset.y - baseY) / (baseY * 2)) ) / 1))
				prevTile = layer
				if (offset.x > -baseX) then
					break
				end
			end -- col
			if (offset.y < -baseY) then
				break
			end
		end -- row
	end
end
