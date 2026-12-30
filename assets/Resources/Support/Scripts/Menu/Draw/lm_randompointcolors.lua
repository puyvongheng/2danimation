-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_RandomPointColors"

-- **************************************************
-- General information about this script
-- **************************************************

LM_RandomPointColors = {}

LM_RandomPointColors.BASE_STR = 2480

function LM_RandomPointColors:Name()
	return "RandomPointColors"
end

function LM_RandomPointColors:Version()
	return "11.0"
end

function LM_RandomPointColors:Description()
	return MOHO.Localize("/Scripts/Menu/RandomPointColors/Description=Randomizes the point colors on the selected vector layer.")
end

function LM_RandomPointColors:Creator()
	return "Lost Marble LLC"
end

function LM_RandomPointColors:UILabel()
	return(MOHO.Localize("/Scripts/Menu/RandomPointColors/RandomPointColors=Random Point Colors"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_RandomPointColors:IsEnabled(moho)
	return true
end

function LM_RandomPointColors:ConvertLayer(moho, layer)
	if (layer:LayerType() == MOHO.LT_VECTOR and (layer:SecondarySelection() or layer == moho.layer)) then
		local vectorLayer = moho:LayerAsVector(layer)
		local mesh = vectorLayer:Mesh()
		for i = mesh:CountShapes(), 1, -1 do
			local shape = mesh:Shape(i - 1)
			local shapeCol = shape.fMyStyle.fFillCol.value
			if (shape.fHasFill) then
				shapeCol = shape.fMyStyle.fFillCol.value
				if (shape.fInheritedStyle and shape.fInheritedStyle.fDefineFillCol) then
					shapeCol = shape.fInheritedStyle.fFillCol.value
				end
				if (shape.fInheritedStyle2 and shape.fInheritedStyle2.fDefineFillCol) then
					shapeCol = shape.fInheritedStyle2.fFillCol.value
				end
				if (shape.fMyStyle.fDefineFillCol) then
					shapeCol = shape.fMyStyle.fFillCol.value
				end
			else
				shapeCol = shape.fMyStyle.fLineCol.value
				if (shape.fInheritedStyle and shape.fInheritedStyle.fDefineLineCol) then
					shapeCol = shape.fInheritedStyle.fLineCol.value
				end
				if (shape.fInheritedStyle2 and shape.fInheritedStyle2.fDefineLineCol) then
					shapeCol = shape.fInheritedStyle2.fLineCol.value
				end
				if (shape.fMyStyle.fDefineLineCol) then
					shapeCol = shape.fMyStyle.fLineCol.value
				end
			end
			for j = 1, shape:CountPoints() do
				local pt = mesh:Point(shape:GetPoint(j - 1))
				pt.fColored = true
				local hsvCol = LM.ColorOps:Rgb2Hsv(shapeCol)
				local tempVal = 0
				tempVal = hsvCol.h + math.random(-10, 10)
				if (tempVal < 0) then
					tempVal = tempVal + 256
				end
				if (tempVal > 255) then
					tempVal = tempVal - 256
				end
				hsvCol.h = tempVal
				tempVal = hsvCol.s + math.random(-60, 60)
				hsvCol.s = LM.Clamp(tempVal, 0, 255)
				tempVal = hsvCol.v + math.random(-20, 20)
				hsvCol.v = LM.Clamp(tempVal, 0, 255)
				pt.fColor:SetValue(0, LM.ColorOps:Hsv2Rgb(hsvCol))
			end
		end
	elseif layer:IsGroupType() then
		local groupLayer = moho:LayerAsGroup(layer)
		for i = 1, groupLayer:CountLayers() do
			local subLayer = groupLayer:Layer(i - 1)
			self:ConvertLayer(moho, subLayer)
		end
	end
end

function LM_RandomPointColors:Run(moho)
	moho.document:PrepMultiUndo()
	moho.document:SetDirty()

	if (moho.document:CountSelectedLayers() > 1) then
		for i = 1, moho.document:CountLayers() do
			local layer = moho.document:Layer(i - 1)
			self:ConvertLayer(moho, layer)
		end
	else
		self:ConvertLayer(moho, moho.layer)
	end
end
