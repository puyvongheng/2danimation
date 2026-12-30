-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Fisheye"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Fisheye = {}

LM_Fisheye.BASE_STR = 2405

function LM_Fisheye:Name()
	return "Fisheye"
end

function LM_Fisheye:Version()
	return "9.3"
end

function LM_Fisheye:Description()
	return MOHO.Localize("/Scripts/Menu/Fisheye/Description=Removes the distortion from a full-frame fisheye photo.")
end

function LM_Fisheye:Creator()
	return "Lost Marble LLC"
end

function LM_Fisheye:UILabel()
	return(MOHO.Localize("/Scripts/Menu/Fisheye/Fisheye=Fisheye"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Fisheye:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	if (moho.layer:LayerType() ~= MOHO.LT_IMAGE) then
		return false
	end
	return true
end

function LM_Fisheye:Run(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	local layer = moho:CreateNewLayer(MOHO.LT_3D)
	local mesh = moho:Mesh3D()
	if (mesh == nil) then
		return
	end
	imageLayer:SetVisible(false)
	local layer3D = moho:LayerAs3D(layer)
	mesh:SetClockwise(true)
	layer3D.f3DOptions.fShadingMode = MOHO.SHADING_NONE
	layer3D.f3DOptions.fBackfaceRemoval = true
	layer3D.f3DOptions.fSilhouetteEdges = false
	layer3D.f3DOptions.fMaterialEdges = false
	layer3D.f3DOptions.fCreaseEdges = false
	layer3D.fTranslation:SetValue(0, moho.document.fCameraTrack.value)

	moho.document:SetDirty()

	local v = LM.Vector3:new_local()
	local uv = LM.Vector2:new_local()
	local radius = 2
	local incLat = 24
	local incLon = 48
	local w = imageLayer:PixelWidth()
	local h = imageLayer:PixelHeight()
	local pixelRadius = math.sqrt((w / 2) * (w / 2) + (h / 2) * (h / 2))
	local material = mesh:CreateNewMaterial()
	material:SetTexturePath(imageLayer:SourceImage())

	for lat = 0, incLat do
		uv.y = lat / incLat
		for lon = 0, incLon do
			v:Set(-w / 2 + w * lon / incLon, h / 2 - h * lat / incLat, 0)
			local phi = (math.pi / 2) * (v:Mag() / pixelRadius)
			local theta = math.atan(-v.x, v.y)
			v:Set(0, 0, -radius)
			v:Rotate(LM.X_AXIS, phi)
			v:Rotate(LM.Z_AXIS, theta)
			mesh:AddPoint(v)
			uv.x = lon / incLon
			mesh:AddTexturePoint(uv)
		end
	end

	for lat = 0, incLat - 1 do
		for lon = 0, incLon - 1 do
			mesh:AddFaceWithTexture((lon) + (lat) * (incLon + 1),
									(lon + 1) + (lat) * (incLon + 1),
									(lon + 1) + (lat + 1) * (incLon + 1))
			mesh:AddFaceWithTexture((lon) + (lat) * (incLon + 1),
									(lon + 1) + (lat + 1) * (incLon + 1),
									(lon) + (lat + 1) * (incLon + 1))
		end
	end

	mesh:RebuildEdgeList()
end
