-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "RT_BreakApartShapes"

-- **************************************************
-- General information about this script
-- **************************************************

RT_BreakApartShapes = {}

function RT_BreakApartShapes:Name()
    return "RT_BreakApartShapes"
end

function RT_BreakApartShapes:Version()
    return "1.0"
end

function RT_BreakApartShapes:Description()
    return "Break apart shapes with all points currently selected into separate layers"
end

function RT_BreakApartShapes:Creator()
    return "Rudiger"
end

function RT_BreakApartShapes:UILabel()
    return("RT: Break Apart Shapes")
end

function RT_BreakApartShapes:LoadPrefs(prefs)
    self.separate_layers = prefs:GetBool("RT_BreakApartShapes.separate_layers", true)
    self.single_layer = prefs:GetBool("RT_BreakApartShapes.single_layer", false)
    self.separate_geometry = prefs:GetBool("RT_BreakApartShapes.separate_geometry", false)
    self.filled_shapes_only = prefs:GetBool("RT_BreakApartShapes.filled_shapes_only", false)
    self.use_shape_names = prefs:GetBool("RT_BreakApartShapes.use_shape_names", false)
    self.use_group_names = prefs:GetBool("RT_BreakApartShapes.use_group_names", false)
end

function RT_BreakApartShapes:SavePrefs(prefs)
    prefs:SetBool("RT_BreakApartShapes.separate_layers", self.separate_layers)
    prefs:SetBool("RT_BreakApartShapes.single_layer", self.single_layer)
    prefs:SetBool("RT_BreakApartShapes.separate_geometry", self.separate_geometry)
    prefs:SetBool("RT_BreakApartShapes.filled_shapes_only", self.filled_shapes_only)
    prefs:SetBool("RT_BreakApartShapes.use_shape_names", self.use_shape_names)
    prefs:SetBool("RT_BreakApartShapes.use_group_names", self.use_group_names)
end

--  **************************************************
-- Create dialog for selecting break apart method
--  **************************************************
local RT_BreakApartShapesDialog = {}

RT_BreakApartShapesDialog.UPDATE = MOHO.MSG_BASE
RT_BreakApartShapesDialog.SEPARATELAYERS = MOHO.MSG_BASE+1
RT_BreakApartShapesDialog.SINGLELAYER = MOHO.MSG_BASE+2

function RT_BreakApartShapesDialog:new(moho)
    
    -- This is what gets returned
    local d = LM.GUI.SimpleDialog("Break Apart Shapes", RT_BreakApartShapesDialog)
	
    local l = d:GetLayout()

    d.moho = moho

    -- Create radio buttons:
    -- 1. Separate layers
    -- 2. Single layer

    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Warning1=Warning: If the selection contains a large number of shapes and/or points, the application may ")), LM.GUI.ALIGN_LEFT)
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Warning2=temporarily stop responding while it waits for the script to finish running.")), LM.GUI.ALIGN_LEFT)
l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Warning3=To optimize performance, it is recommended that you delete any shapes associated with the ")), LM.GUI.ALIGN_LEFT)
l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Warning4=selected points that you don't want to be exported.")), LM.GUI.ALIGN_LEFT)
    l:AddChild(LM.GUI.StaticText(""))

    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Note1=Select break apart method:")), LM.GUI.ALIGN_LEFT)
    l:Indent()
    d.separate_layers_radio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Separate=Put each shape in its own layer and group them together"), self.UPDATE)
    l:AddChild(d.separate_layers_radio, LM.GUI.ALIGN_LEFT)
    d.single_layer_radio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Single=Put all shapes in one layer"), self.UPDATE)
    l:AddChild(d.single_layer_radio, LM.GUI.ALIGN_LEFT)
    l:Indent()
    d.separate_geometry_chkbox = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Geometry=Create separate geometry for each shape"))
    l:AddChild(d.separate_geometry_chkbox, LM.GUI.ALIGN_LEFT)
    l:Unindent()
    l:Unindent()

    d.filled_shapes_only_chkbox = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/BreakApartShapes/Filled=Filled shapes only"))
    l:AddChild(d.filled_shapes_only_chkbox, LM.GUI.ALIGN_LEFT)

    d.use_group_names_chkbox = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/BreakApartShapes/GroupNames=Use group names for layer names"))
    l:AddChild(d.use_group_names_chkbox, LM.GUI.ALIGN_LEFT)

    d.use_shape_names_chkbox = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/BreakApartShapes/ShapeNames=Use shape names for layer names"))
    l:AddChild(d.use_shape_names_chkbox, LM.GUI.ALIGN_LEFT)

    return d
end

function RT_BreakApartShapesDialog:UpdateWidgets()
    self.separate_layers_radio:SetValue(RT_BreakApartShapes.separate_layers)
    self.single_layer_radio:SetValue(RT_BreakApartShapes.single_layer)
    self.separate_geometry_chkbox:SetValue(RT_BreakApartShapes.separate_geometry)
    self.filled_shapes_only_chkbox:SetValue(RT_BreakApartShapes.filled_shapes_only)
    self.use_shape_names_chkbox:SetValue(RT_BreakApartShapes.use_shape_names)
    self.use_group_names_chkbox:SetValue(RT_BreakApartShapes.use_group_names)
end

function RT_BreakApartShapesDialog:OnValidate()
end

function RT_BreakApartShapesDialog:HandleMessage(what)
    RT_BreakApartShapes.separate_layers = self.separate_layers_radio:Value()
    RT_BreakApartShapes.single_layer = self.single_layer_radio:Value()
end

function RT_BreakApartShapesDialog:OnOK()
    RT_BreakApartShapes.separate_geometry = self.separate_geometry_chkbox:Value()
    RT_BreakApartShapes.filled_shapes_only = self.filled_shapes_only_chkbox:Value()
    RT_BreakApartShapes.use_shape_names = self.use_shape_names_chkbox:Value()
    RT_BreakApartShapes.use_group_names = self.use_group_names_chkbox:Value()
end
-------------------------------------------------------------------------------
-------------------------------------------------------------------------------

function RT_BreakApartShapes:GetParent(moho)
    -- Get parent of current layer
    local layer = moho.layer
    local parent = layer:Parent()   
    if (parent == nil) then
      parent = moho.document
    end
    return parent 
end

function RT_BreakApartShapes:CreateLayer(moho, parent, layer_id)
    -- Create new layer as child of parent just above layer_id
    local frame = moho.frame
    local layer = moho.layer
    local is_first_layer = false

    -- Select current layer in stack
    if (parent:CountLayers() > 0) then
        moho:SetSelLayer(parent:Layer(layer_id))
    else
        -- Must be the first layer of a group layer
        is_first_layer = true
    end

    -- Go to frame 0 before creating new layer
    moho:SetCurFrame(0)

    -- Create layer
    local new_layer = moho:CreateNewLayer(MOHO.LT_VECTOR, false)

    if (is_first_layer) then
        -- Have to explicitly place first layer in group layer
	moho:PlaceLayerInGroup(new_layer, parent, true, false)
    end

    -- Restore current frame
    moho:SetCurFrame(frame)

    -- Restore current layer
    moho:SetSelLayer(layer)

    return new_layer

end

function RT_BreakApartShapes:to_set(list)
    -- Convert list to set
    local set = {}
    local i
    local item

    for i, item in ipairs(list) do
        set[item] = i-1
    end

    return set

end

function RT_BreakApartShapes:GetShapeGroupName(moho, shape)
    -- Get group name corresponding to shape (Return "" if there isn't one)

    local mesh = moho:Mesh()
    local i, j

    -- Get all IDs of points associated with shape
    local point_ids = self:GetShapePointIDs(moho, shape, false)

    -- Get list of all group ids that first point belongs to
    local point_id = point_ids[1]
    local group_ids = {}
    local group
    for i = 0, mesh:CountGroups()-1 do
        group = mesh:Group(i)
	if group:ContainsPointID(point_id) then
	    table.insert(group_ids, i)
	end
    end 

    -- Knock out IDs for groups that any of the other points don't belong to
    local new_group_ids
    local group_id
    for j = 2, #point_ids do
        point_id = point_ids[j]
	new_group_ids = {}	
	for i, group_id in ipairs(group_ids) do
            group = mesh:Group(group_id)
	    if group:ContainsPointID(point_id) then
	        table.insert(new_group_ids, group_id) 
	    end
	end
	group_ids = new_group_ids
    end
    
    local group_name
    if #group_ids == 0 then
        group_name = ""
    else
        group_name = mesh:Group(group_ids[1]):Name()
    end

    return group_name

end

function RT_BreakApartShapes:GetShapePointIDs(moho, shape, select)
    -- Get list of all points that belong to shape and optionally select them
    local mesh = moho:Mesh()
    local curveID = 0
    local segID = 0
    local curve
    local point_ids = {}
    local point_id
    local i, j

    for i = 0, shape:CountEdges()-1 do
        curveID, segID = shape:GetEdge(i, curveID, segID)
	curve = mesh:Curve(curveID)

	-- Add both point IDs belonging to segment to list,
	-- unless they are already in it
	for j = 0, 1 do
	    point_id = mesh:PointID(curve:Point(segID+j))
	    if (self:to_set(point_ids)[point_id] == nil) then
	        table.insert(point_ids, point_id)
	        if (select) then
	            -- Select point
	            curve:Point(segID+j).fSelected = true
		end
	    end
	end
    end

    return point_ids

end

function RT_BreakApartShapes:ShapeAllPointsSelected(moho, shape)
    -- Check whether all points that belong to shape are selected
    -- The built in method shape:AllPointsSelected() isn't behaving as expected
    local mesh = moho:Mesh()
    local curveID = 0
    local segID = 0
    local curve

    local i
    local selected = true
    for i = 0, shape:CountEdges()-1 do
        curveID, segID = shape:GetEdge(i, curveID, segID)
	curve = mesh:Curve(curveID)

	-- Select both points belonging to segment
	if (not (curve:Point(segID).fSelected and curve:Point(segID+1).fSelected)) then
	    selected = false
	    break
	end
    end

    return selected
end

function RT_BreakApartShapes:CreateShape(moho, shape)
    -- Create new shape using selected points
    local mesh = moho:Mesh()
    local fill_allowed = shape.fFillAllowed
    local new_shape_id = moho:CreateShape(fill_allowed)

    if (new_shape_id < 0) then
        -- Shouldn't be necessary if shape's fFillAllowed flag was set correctly
	new_shape_id = moho:CreateShape(false)
	fill_allowed = false
    end
    if (new_shape_id >= 0) then
        new_shape = mesh:Shape(new_shape_id)
	
    	-- Transfer all shape properties
	new_shape:CopyStyleProperties(shape)
	new_shape:SetName(shape:Name())
        new_shape.fFillAllowed = fill_allowed
	new_shape.fHasFill = shape.fHasFill
	new_shape.fHasOutline = shape.fHasOutline
    end
    return new_shape_id
end

function RT_BreakApartShapes:CopyShape(moho, shape, dest_layer)
    -- Copy shape to destination layer
    local mesh = moho:Mesh()
    local layer = moho.layer
    local new_shape

    -- Deselect points in source layer
    mesh:SelectNone()

    -- Select points that belong to shape in source layer
    self:GetShapePointIDs(moho, shape, true)

    -- Copy selected points
    moho:CopyAlternate(mesh)

    -- Deselect points in source layer
    mesh:SelectNone()

    -- Select destination layer
    moho:SetSelLayer(dest_layer)    
    local mesh = moho:Mesh()

    -- Store current number of shapes in layer so we know if any new ones are copied over with points
    local count_shapes = mesh:CountShapes()

    -- Paste copied points to destination layer
    moho:PasteAlternate()

    -- Delete any shapes that might have been copied over with new points
    local i
    for i = count_shapes, mesh:CountShapes()-1 do
        mesh:DeleteShape(count_shapes)
    end

    -- Create new shape using pasted points
    self:CreateShape(moho, shape)
        
    -- Deselect points on destination layer 
    mesh:SelectNone()

    -- Return to source layer
    moho:SetSelLayer(layer)

end

function RT_BreakApartShapes:CopyShapesSeparateLayers(moho)
    -- Copy shapes with all points selected to separate layers
    -- Useful for breaking apart single-shape objects in one step
    local mesh = moho:Mesh()
    local layer = moho.layer
    local selected_shape_ids = {}
    local shape_id
    local shape
    local selected_point_ids = {}
    local point_id
    local point
    local parent
    local layer_id
    local group_layer
    local i

    -- Go through shapes and store which ones are selected
    for shape_id = 0, mesh:CountShapes()-1 do
    	shape = mesh:Shape(shape_id)
	if (not self.filled_shapes_only or shape.fHasFill) then
	    if (self:ShapeAllPointsSelected(moho, shape)) then
	        table.insert(selected_shape_ids, shape_id)
	    end
	end
    end

    -- Go through points and store which ones are selected
    for point_id = 0, mesh:CountPoints()-1 do        
    	point = mesh:Point(point_id)
	if (point.fSelected) then
	    table.insert(selected_point_ids, point_id)
	end
    end
    
    if (#selected_shape_ids == 0) then
        -- No shapes selected
        return
    end

    -- Create group layer for putting generated layers in
    group_layer = moho:CreateNewLayer(MOHO.LT_GROUP, false)
    parent = moho:LayerAsGroup(group_layer)
    layer_id = -1
    
    -- Restore current layer
    moho:SetSelLayer(layer)

    -- Go through selected shapes
    for i, shape_id in ipairs(selected_shape_ids) do
        shape = mesh:Shape(shape_id)
    
	-- Create new layer
    	new_layer = self:CreateLayer(moho, parent, layer_id)	
	layer_id = layer_id + 1

    	-- Set name of new layer
	-- Generate layer name automatically by default
    	local name = "Layer "..(layer_id)
	if (self.use_group_names) then
	    local group_name = self:GetShapeGroupName(moho, shape)
	    if (group_name ~= "") then
	        -- Use group name for layer name
    	        name = group_name
	    end
	end
	-- Make shape name override group name
	if (self.use_shape_names) then
	    local shape_name = shape:Name()
	    if (shape_name ~= "") then
	        -- Use shape name for layer name
    	        name = shape_name
	    end
	end
    	new_layer:SetName(name)

    	-- Copy shape to new layer
    	self:CopyShape(moho, shape, new_layer)

    end

    -- Restore orignal points selection
    for i, point_id in ipairs(selected_point_ids) do     
    	point = mesh:Point(point_id)
	point.fSelected = true
    end

    -- Collapse group layer
    parent:Expand(false)
    moho:SetSelLayer(parent)

    -- Make current layer invisible
    layer:SetVisible(false)

end

function RT_BreakApartShapes:CopyShapesSingleLayer(moho)
    -- Copy shapes with all points selected to single layer
    -- Useful for breaking apart multi-shape objects one region at a time
    local mesh = moho:Mesh()
    local layer = moho.layer
    local selected_shape_ids = {}
    local shape_id
    local shape
    local parent
    local layer_id
    local selected_point_ids = {}
    local point_ids_map = {}
    local point_id
    local point
    local shape_point_ids
    local dest_point_id
    local new_mesh
    local i, j

    -- Go through shapes and store which ones are selected
    for shape_id = 0, mesh:CountShapes()-1 do
    	shape = mesh:Shape(shape_id)
	if (self:ShapeAllPointsSelected(moho, shape)) then
	    table.insert(selected_shape_ids, shape_id)
	end
    end
    
    -- Go through points and store which ones are selected
    for point_id = 0, mesh:CountPoints()-1 do        
    	point = mesh:Point(point_id)
	if (point.fSelected) then
	    table.insert(selected_point_ids, point_id)
	end
    end

    if (#selected_point_ids == 0) then
        -- No points selected
        return
    end

    -- Create layer to copy all selected shapes to
    parent = self:GetParent(moho)
    layer_id = parent:LayerID(layer)
    new_layer = self:CreateLayer(moho, parent, layer_id)

    if (not self.separate_geometry) then

        -- Copy selected points
        moho:CopyAlternate(mesh)

        -- Deselect points in source layer
        --mesh:SelectNone()

        -- Select destination layer
        moho:SetSelLayer(new_layer)    
        local new_mesh = moho:Mesh()

        -- Store current number of shapes in layer so we know if any new ones are copied over with points
        local count_shapes = new_mesh:CountShapes()

        -- Paste copied points to destination layer
        moho:PasteAlternate()

        -- Delete any shapes that might have been copied over with new points
        for i = count_shapes, new_mesh:CountShapes()-1 do
            new_mesh:DeleteShape(count_shapes)
        end

        -- Deselect points in destination layer
        new_mesh:SelectNone()
    
        -- Turn selected_point_ids list into a set so we can use it as a point_id map from 
        -- the source layer to the destination layer
        point_ids_map = self:to_set(selected_point_ids)

        -- Restore current layer
        moho:SetSelLayer(layer)

        -- Go through selected shapes
        for i, shape_id in ipairs(selected_shape_ids) do
            mesh = moho:Mesh()
            shape = mesh:Shape(shape_id)
    
            -- Collect list of point_ids that belong to shape in source layer
	    shape_point_ids = self:GetShapePointIDs(moho, shape, false)
	
	    -- Select destination layer
    	    moho:SetSelLayer(new_layer)
    	    new_mesh = moho:Mesh()
	
	    -- Select points corresponding to shape points in source layer using point_ids_map
	    for j, point_id in ipairs(shape_point_ids) do
	        dest_point_id = point_ids_map[point_id]
	        if (dest_point_id ~= nil) then
	            new_mesh:Point(dest_point_id).fSelected = true
                end
	    end
    
            -- Create new shape using selected points
	    self:CreateShape(moho, shape)

            -- Deselect points on destination layer 
            new_mesh:SelectNone()

            -- Return to source layer
            moho:SetSelLayer(layer)
	end
    else
        -- Create separate geometry for each shape

        -- Go through selected shapes
        for i, shape_id in ipairs(selected_shape_ids) do
            shape = mesh:Shape(shape_id)

    	    -- Copy shape to new layer
    	    self:CopyShape(moho, shape, new_layer)
	end   

	-- Restore orignal points selection
        for i, point_id in ipairs(selected_point_ids) do     
    	    point = mesh:Point(point_id)
	    point.fSelected = true
        end
	    
    end

end

function RT_BreakApartShapes:IsEnabled(moho)
    -- Only enable script for vector layers
    if (moho.layer:LayerType() == MOHO.LT_VECTOR) then
        return true
    else
        return false
    end

end

function RT_BreakApartShapes:Run(moho)
    -- Main function called by application

    if (moho:Mesh() == nil) then
        return
    end
    
    local dlog = RT_BreakApartShapesDialog:new(moho)
    if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
	return
    end

	moho.document:PrepUndo(NULL)
    moho.document:SetDirty()

    if (self.separate_layers) then
        self:CopyShapesSeparateLayers(moho)
    else
        self:CopyShapesSingleLayer(moho)
    end

end

