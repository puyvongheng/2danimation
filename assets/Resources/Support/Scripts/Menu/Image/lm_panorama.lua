-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Panorama"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Panorama = {}

LM_Panorama.BASE_STR = 2405

function LM_Panorama:Name()
	return "Spherical Panorama"
end

function LM_Panorama:Version()
	return "9.3"
end

function LM_Panorama:Description()
	return MOHO.Localize("/Scripts/Menu/Panorama/Description=Converts an image layer into a spherical panorama.")
end

function LM_Panorama:Creator()
	return "Lost Marble LLC"
end

function LM_Panorama:UILabel()
	return(MOHO.Localize("/Scripts/Menu/Panorama/SphericalPanorama=Spherical Panorama"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Panorama:IsEnabled(moho)
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	if (moho.layer:LayerType() ~= MOHO.LT_IMAGE) then
		return false
	end
	return true
end

function LM_Panorama:Run(moho)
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
	local startPhi = 0
	local endPhi = math.pi
	local material = mesh:CreateNewMaterial()
	material:SetTexturePath(imageLayer:SourceImage())

	endPhi = 2.0 * math.pi * imageLayer:PixelHeight() / imageLayer:PixelWidth()
	if (endPhi < math.pi) then
		startPhi = (math.pi - endPhi) / 2
		endPhi = math.pi - startPhi
	else
		endPhi = math.pi
	end

	for lat = 0, incLat do
		uv.y = lat / incLat
		for lon = 0, incLon do
			v:Set(0, radius, 0)
			v:Rotate(LM.X_AXIS, startPhi + (endPhi - startPhi) * lat / incLat)
			v:Rotate(LM.Y_AXIS, -math.pi * 2.0 * lon / incLon)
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
