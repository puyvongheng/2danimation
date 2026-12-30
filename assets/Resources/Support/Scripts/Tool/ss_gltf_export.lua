-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************
ScriptName = "SS_glTFExport"

-- **************************************************
-- glTF Export - Export glTF 2.0 animation assets
-- version:      1.1.1
-- by:           Sam Cogheil (SimplSam) and Lost Marble LLC
-- **************************************************

--[[
    ***** SPECIAL THANKS to:
    *    Stan (and team) @ MOHO Scripting -- https://mohoscripting.com
    *    The friendly faces @ Lost Marble Moho forum -- https://www.lostmarble.com/forum
    *    glTF ref docs: https://www.khronos.org/gltf/ (Team Khronos)
]]

-- **************************************************
-- General information about this script
-- **************************************************

SS_glTFExport = {}
SS_glTFExport.APP_Version = "1.1"

local SS_glTFExportDialog = {}

local json                  -- for JSON Lua library
local base64                -- for Base64 Lua library

SS_config = SS_config or {} -- Custom Configs settings

function SS_glTFExport:Name()
    return 'glTF 2.0 Export'
end

function SS_glTFExport:Version()
    return self.APP_Version
end

function SS_glTFExport:UILabel()
    return 'glTF 2.0 Export'
end

function SS_glTFExport:Creator()
    return 'Lost Marble LLC'
end

function SS_glTFExport:Description()
    return 'Export glTF 2.0 animation files'
end

-- **************************************************
-- Is Relevant / Is Enabled
-- **************************************************

function SS_glTFExport:IsRelevant(moho)
    if (not SS_did_resources_package_path) then
        package.path = package.path .. ";" .. moho:UserAppDir() .. "/scripts/scriptresources/?.lua;"
        SS_did_resources_package_path = true
    end
    if (not SS_did_resources_package_cpath) then
        package.cpath = package.cpath .. ";" .. moho:UserAppDir() .. "/scripts/scriptresources/?.dll;"
        SS_did_resources_package_cpath = true
    end

    json = json or require("ss_gltf_export/json")
    base64 = base64 or require("ss_gltf_export/base64")
    self._MOHO_Version = moho:AppVersion() and moho:AppVersion():match("(%d+%.?%d*)") + 0 or -1

    return false
end

function SS_glTFExport:IsEnabled(moho)
    return true
end

function SS_glTFExport:ColorizeIcon(moho)
    return false
end

-- **************************************************
-- Static Recurring Values
-- **************************************************

local tn = tonumber
local ti = math.tointeger or tonumber
local ts = tostring

local hasLogOption = false

SS_glTFExport.LAYER_HIDE = false
SS_glTFExport.LAYER_SHOW = true

SS_glTFExport.TYPE_SCALAR = "SCALAR"
SS_glTFExport.TYPE_VEC2 = "VEC2"
SS_glTFExport.TYPE_VEC3 = "VEC3"
SS_glTFExport.TYPE_VEC4 = "VEC4"
SS_glTFExport.TYPE_MAT4 = "MAT4"
SS_glTFExport.QUANTITY_WIDTHS = {
    SCALAR = 1,
    VEC2 = 2,
    VEC3 = 3,
    VEC4 = 4,
    MAT4 = 4
}

SS_glTFExport.ARRAY_BUFFER = 34962
SS_glTFExport.EL_ARRAY_BUFFER = 34963

SS_glTFExport.FILTR_NEAREST = 9728
SS_glTFExport.FILTR_LINEAR = 9729
SS_glTFExport.FILTR_NEAR_NEAR = 9984
SS_glTFExport.FILTR_LINR_NEAR = 9985
SS_glTFExport.FILTR_NEAR_LINR = 9986
SS_glTFExport.FILTR_LINR_LINR = 9987

SS_glTFExport.WRAP_CLAMP_EDGE = 33071 -- Clamp to Edge
SS_glTFExport.WRAP_MIRRORED = 33648   -- Mirrored Repeat
SS_glTFExport.WRAP_REPEAT = 10497

SS_glTFExport.BYTE = 5120    -- 1 byte (Signed, twos)
SS_glTFExport.U_BYTE = 5121  -- 1 byte
SS_glTFExport.SHORT = 5122   -- 2 byte (Signed, twos)
SS_glTFExport.U_SHORT = 5123 -- 2 byte
SS_glTFExport.U_INT = 5125   -- 4 byte
SS_glTFExport.FLOAT = 5126   -- 4 byte (signed, single precise)
SS_glTFExport.DATA_WIDTHS = {
    [5120] = 1,
    [5121] = 1,
    [5122] = 2,
    [5123] = 2,
    [5125] = 4,
    [5126] = 4
}
SS_glTFExport.FLOAT_WIDTH = 4
SS_glTFExport.SHORT_WIDTH = 2
SS_glTFExport.BYTE_WIDTH = 1

SS_glTFExport.HEADER_GLTF = 0x46546C67 -- 'glTF' text
SS_glTFExport.HEADER_JSON = 0x4E4F534A -- 'JSON' text
SS_glTFExport.HEADER_BIN = 0x004E4942  -- 'BIN' text

SS_glTFExport.TRANSTYPE_LAYER = 1
SS_glTFExport.TRANSTYPE_BONE = 2

SS_glTFExport.CHILDSTYPE_NONE = 1
SS_glTFExport.CHILDSTYPE_SCENE = 2
SS_glTFExport.CHILDSTYPE_BONE = 3
SS_glTFExport.CHILDSTYPE_GROUP = 4
SS_glTFExport.CHILDSTYPE_BONES = 5
SS_glTFExport.CHILDSTYPES = { "None", "Scene", "Bone", "Group", "Bones" }

SS_glTFExport.PARENTTYPE_ROOT = 1
SS_glTFExport.PARENTTYPE_GROUP = 2
SS_glTFExport.PARENTTYPE_BONES = 3
SS_glTFExport.PARENTTYPE_SWITCH = 4
SS_glTFExport.PARENTTYPES = { "Root", "Group", "Bones", "Switch" }

SS_glTFExport.STRETCH_LINEAR = 0
SS_glTFExport.STRETCH_UNIFORM = 1
SS_glTFExport.STRETCH_SQUASH = 2

SS_glTFExport.BASE64_HEADER = "data:application/gltf-buffer;base64,"

SS_glTFExport.DEFAULT_TAKE = "Mainline"
SS_glTFExport.doStopFrame = false    -- expand to full doc length
SS_glTFExport._MOHO_Version = -1
SS_glTFExport.MIN_BONE_INFLUENCE = 0 -- 0.0001 #05.02 broke NightBoy {calavera (Warp)}
SS_glTFExport.MIN_BONE_SCALE = 0.10  -- 10% to Prevent Super large (no FBF) and DIV0 issues (anit-scale)

SS_glTFExport.LOG_LEVELS = {
    NONE = 1,
    INFO = 2,
    DEBUG = 6
}                                                          -- , WARN = 3, ERR = 4, ALL = 5, DEBUG = 6
SS_glTFExport.LOG_LEVELS_STR = { "NONE", "INFO", "DEBUG" } -- ,"WARN", "ERR", "ALL", "DEBUG"
SS_glTFExport.LOG_LEVEL_NONE = SS_glTFExport.LOG_LEVELS["NONE"]
SS_glTFExport.LOG_LEVEL_INFO = SS_glTFExport.LOG_LEVELS["INFO"]
SS_glTFExport.LOG_LEVEL_DEBUG = SS_glTFExport.LOG_LEVELS["DEBUG"]

SS_glTFExport.RE_RENDER = { false, true, 1, -1 }
SS_glTFExport.RE_RENDER_REV = {
    None = 1,
    All = 2,
    Selected = 3,
    Once = 4
}
SS_glTFExport.RE_RENDER_STR = { "None", "All", "Selected", "Once" }

-- UI Config limts
SS_glTFExport.MIN_GLTF_FBFSTEP = 1
SS_glTFExport.MAX_GLTF_FBFSTEP = 999
SS_glTFExport.MIN_GLTF_GRID_DENSITY = 1
SS_glTFExport.MAX_GLTF_GRID_DENSITY = 100
SS_glTFExport.MIN_GLTF_SCALE = .1
SS_glTFExport.MAX_GLTF_SCALE = 10
SS_glTFExport.MIN_GLTF_ZOFFSET = 0.1
SS_glTFExport.MAX_GLTF_ZOFFSET = 100
SS_glTFExport.Z_OFFSETTER = -0.0001

-- UI Config defaults
SS_glTFExport.gltf_exportGLB_ = true
SS_glTFExport.gltf_exportGLTF_ = false
SS_glTFExport.gltf_FBF_ = false
SS_glTFExport.gltf_FBFStep_ = 1
SS_glTFExport.gltf_gridDensity_ = 20
SS_glTFExport.gltf_renderid_ = SS_glTFExport.RE_RENDER_REV["None"]
SS_glTFExport.gltf_render_ = SS_glTFExport.RE_RENDER[SS_glTFExport.gltf_renderid]
SS_glTFExport.gltf_scale_ = 1 -- 100%
SS_glTFExport.gltf_logLevel_ = SS_glTFExport.LOG_LEVEL_NONE
SS_glTFExport.gltf_logDelayed_ = true
SS_glTFExport.gltf_zOffset_ = 1
SS_glTFExport.gltf_comment_ = ""
SS_glTFExport.gltf_copyright_ = ""
SS_glTFExport.gltf_fileName_ = ""
SS_glTFExport.gltf_folderPath_ = ""
SS_glTFExport.gltf_pathChecked_ = 0 -- SS_glTFExportDialog.GLTF_PATH_SAMEAS_ID
SS_glTFExport.gltf_meshgrid_ = 16

SS_glTFExport.gltf_pathList = {}

-- **************************************************
-- Prefs
-- **************************************************

function SS_glTFExport:LoadPrefs(prefs)
    self.gltf_exportGLB = prefs:GetBool("SS_glTFExport.gltf_exportGLB", self.gltf_exportGLB_)
    self.gltf_exportGLTF = prefs:GetBool("SS_glTFExport.gltf_exportGLTF", self.gltf_exportGLTF_)
    self.gltf_FBF = prefs:GetBool("SS_glTFExport.gltf_FBF", self.gltf_FBF_)
    self.gltf_flipZOrder = prefs:GetBool("SS_glTFExport.gltf_flipZOrder", self.gltf_flipZOrder_)
    self.gltf_FBFStep = prefs:GetInt("SS_glTFExport.gltf_FBFStep", self.gltf_FBFStep_)
    self.gltf_gridDensity = prefs:GetInt("SS_glTFExport.gltf_gridDensity", self.gltf_gridDensity_)
    self.gltf_renderid = prefs:GetInt("SS_glTFExport.gltf_renderid", self.gltf_renderid_)
    self.gltf_render = self.RE_RENDER[self.gltf_renderid]
    self.gltf_scale = prefs:GetFloat("SS_glTFExport.gltf_scale", self.gltf_scale_)
    self.gltf_logLevel = prefs:GetInt("SS_glTFExport.gltf_logLevel", self.gltf_logLevel_)
    self.gltf_logDelayed = prefs:GetBool("SS_glTFExport.gltf_logDelayed", self.gltf_logDelayed_)
    self.gltf_zOffset = prefs:GetInt("SS_glTFExport.gltf_zOffset", self.gltf_logLevel_)
    self.gltf_comment = prefs:GetString("SS_glTFExport.gltf_comment", "")
    self.gltf_copyright = prefs:GetString("SS_glTFExport.gltf_copyright", "")

    local pathList_count = prefs:GetInt("SS_glTFExport.gltf_pathList_count", 0)
    pathList_count = math.min(pathList_count, SS_glTFExportDialog.GLTF_PATH_MAX_ - SS_glTFExportDialog.GLTF_PATH_)
    for i = 1, pathList_count do
        self.gltf_pathList[i] = prefs:GetString("SS_glTFExport.gltf_pathList_" .. i, nil)
        if (self.gltf_pathList[i] == nil) then
            break
        end
    end
    self.gltf_pathChecked = prefs:GetInt("SS_glTFExport.gltf_pathChecked", self.gltf_pathChecked_) -- check valid..
    self.gltf_pathChecked = (self.gltf_pathChecked <= pathList_count) and self.gltf_pathChecked or
        self.gltf_pathChecked_
end

function SS_glTFExport:SavePrefs(prefs)
    prefs:SetBool("SS_glTFExport.gltf_exportGLB", self.gltf_exportGLB)
    prefs:SetBool("SS_glTFExport.gltf_exportGLTF", self.gltf_exportGLTF)
    prefs:SetBool("SS_glTFExport.gltf_FBF", self.gltf_FBF)
    prefs:SetInt("SS_glTFExport.gltf_FBFStep", self.gltf_FBFStep)
    prefs:SetBool("SS_glTFExport.gltf_flipZOrder", self.gltf_flipZOrder)
    prefs:SetInt("SS_glTFExport.gltf_gridDensity", self.gltf_gridDensity)
    prefs:SetInt("SS_glTFExport.gltf_renderid", self.gltf_renderid)
    prefs:SetFloat("SS_glTFExport.gltf_scale", self.gltf_scale)
    prefs:SetInt("SS_glTFExport.gltf_logLevel", self.gltf_logLevel)
    prefs:SetBool("SS_glTFExport.gltf_logDelayed", self.gltf_logDelayed)
    prefs:SetInt("SS_glTFExport.gltf_zOffset", self.gltf_zOffset)
    prefs:SetString("SS_glTFExport.gltf_comment", self.gltf_comment) -- should be per project?
    prefs:SetString("SS_glTFExport.gltf_copyright", self.gltf_copyright)

    prefs:SetInt("SS_glTFExport.gltf_pathList_count", #self.gltf_pathList)
    for i = 1, #self.gltf_pathList do
        prefs:SetString("SS_glTFExport.gltf_pathList_" .. i, self.gltf_pathList[i])
    end
    prefs:SetInt("SS_glTFExport.gltf_pathChecked", self.gltf_pathChecked)
end

function SS_glTFExport:ResetPrefs()
    -- set to defaults
    self.gltf_exportGLB = self.gltf_exportGLB_
    self.gltf_exportGLTF = self.gltf_exportGLTF_
    self.gltf_FBF = self.gltf_FBF_
    self.gltf_FBFStep = self.gltf_FBFStep_
    self.gltf_flipZOrder = self.gltf_flipZOrder_
    self.gltf_gridDensity = self.gltf_gridDensity_
    self.gltf_renderid = self.gltf_renderid_
    self.gltf_render = self.gltf_render_
    self.gltf_scale = self.gltf_scale_
    self.gltf_logLevel = self.gltf_logLevel_
    self.gltf_logDelayed = self.gltf_logDelayed_
    self.gltf_zOffset = self.gltf_zOffset_
    self.gltf_comment = self.gltf_comment_
    self.gltf_copyright = self.gltf_copyright_
    self.gltf_fileName = self.gltf_fileName_
    self.gltf_folderPath = self.gltf_folderPath_
    self.gltf_pathChecked = self.gltf_pathChecked_
    self.gltf_pathList = {}
end

SS_glTFExport:ResetPrefs()

-- **************************************************
-- The guts of this script
-- **************************************************

function SS_glTFExport:Run(moho)
    -- ********************************************
    -- Inline script code
    -- ********************************************

    -- local function HasTag(tags, tag)
    --     return tags:find("%f[%w_]" .. tag .. "%f[^%w_]") -- exact word match
    -- end
    -- local function HasUserTag(source, tag) -- can be Layer, Doc
    --     return HasTag(source:UserTags(), tag)
    -- end

    local function HasUserTag(source, tag, default) -- Source can be Layer, Doc
        -- default = default and true or false
        return source:UserTags():find("%f[%w_]" .. tag .. "%f[^%w_]") or default
    end

    local function GetUserTagInt(source, tag, default, min, max) -- Get Interger +ve
        local _, _, val = source:UserTags():find(tag .. "=(%d+)")
        val = (val and ti(val)) or default
        if (min and max and val) then
            return LM.Clamp(val, min, max)
        else
            return val
        end
    end

    local function GetUserTagNum(source, tag, default, min, max, reflect) -- Get Number (Int, Real/Float) -ve/+ve
        local _, _, val = source:UserTags():find(tag .. "=(-?%d*%.?%d+)")
        val = (val and tn(val)) or default
        if (min and max) then
            if (reflect and val < 0) then -- reflect range on negative side
                return LM.Clamp(val, -max, -min)
            else
                return LM.Clamp(val, min, max)
            end
        else
            return val
        end
    end

    -- Bool test Config (and value not "" or X)
    local function HasConfig(key, notval)
        notval = notval or "-"
        local val = self[key]
        return (val and (val ~= "") and (val ~= notval))
    end

    local function GetConfig(key, default)
        return self[key] or default
    end

    local function GetConfigNum(key, default, min, max)
        local val = tn(self[key]) or default
        if (min and max) then
            return LM.Clamp(val, min, max)
        else
            return val
        end
    end

    local function GetConfigInt(key, default, min, max)
        local val = ti(self[key]) or default
        if (min and max) then
            return LM.Clamp(val, min, max)
        else
            return val
        end
    end

    -- **************************************************
    -- Dynamic Recurring Values (pre Dialog)
    -- **************************************************

    local logBuffer = "\n"
    local startTime = os.clock()
    local lastTime = startTime
    self.doLogDelayed = GetConfig("gltf_logDelayed")
    self.logLevel = GetConfig("gltf_logLevel", self.gltf_logLevel_)

    local doTargets = true -- Export Targets. BUG: Play: SpaceWoma and EggMan #541011
    local doRenderLayer = moho.layer.RenderLayerImage ~= nil
    local allowDynamics = MOHO.MohoGlobals.EnableBoneDynamics
    local doDynamics = false

    local doNotes = SS_config["_gltf_donotes"] and SS_config["_gltf_donotes" ~= ""] -- 🔍
    local doPerf = SS_config["_gltf_doperf"] and SS_config["_gltf_doperf" ~= ""]

    local mohodoc = moho.document
    local frame00 = 0
    local startFrame = mohodoc:StartFrame()
    local stopFrame = mohodoc:EndFrame()
    local startedFrame = moho.frame
    local maxKeyedFrame = stopFrame
    -- Dictionary with number of frames per action
    local actionsDuration = {}
    -- Dictionary with number of frames per SmartBone Action
    local smartActions = {}
    local meshCounter = 0

    self.doPoseZ = true -- HasConfig("gltf_posez")
    self.gltf_fileName_ = string.match(mohodoc:Name(), "(.+)%..+")
    self.gltf_fileName = self.gltf_fileName_
    self.gltf_folderPath_ = mohodoc:Path() -- full

    self.gltf_folderPath_ = string.sub(self.gltf_folderPath_, 1,
        (string.len(self.gltf_folderPath_) - string.len(mohodoc:Name())))
    self.gltf_folderPath = self.gltf_folderPath_
    self.gltf_pathChecked = self.gltf_pathChecked or self.gltf_pathChecked_

    self.logMode = 0
    self.logLate = true

    local uniqueLayerNames = {}
    local layerByUUID = {}
    local bonesChilds = {}
    local bonesScaled = {}
    local notUniqueNodeName = {}
    local gIndexer = 0

    local sTime, sTimeTot = 0, 0
    local eTimeTot = 0
    local zero10M = 10000000 -- used for 0 index in Tables[]

    -- -------------------------------------------------
    -- Print / Log / Debugging functions
    -- -------------------------------------------------

    local function lprint(...)
        local lString = table.concat({ ... }, " ")
        logBuffer = logBuffer .. "\n" .. lString
    end

    local function dbg(...)
        lprint("dBug:: ", ...)
    end

    local function eprint(...)
        print(" gltfExport ERROR: ", ...)
    end

    local function dprint(...)
        if (self.logLevel > self.LOG_LEVEL_INFO) then
            local now = os.clock()
            if (self.doLogDelayed) then
                if doPerf then
                    lprint(("[%6.2f /%6.2f]"):format(now - startTime, now - lastTime), ...)
                else
                    lprint(("[%.2f]"):format(now - startTime), ...)
                end
                lastTime = now
            else
                print(("[%.2f]"):format(now - startTime), ...)
            end
        end
    end

    local function dprint_(...)
        local now = os.clock()
        if (self.doLogDelayed) then
            -- lprint(("[%.2f]"):format(now - startTime), ...)
            if doPerf then
                lprint(("[%6.2f /%6.2f]"):format(now - startTime, now - lastTime), ...)
            else
                lprint(("[%.2f]"):format(now - startTime), ...)
            end
            lastTime = now
        else
            print(("[%.2f]"):format(now - startTime), ...)
        end
    end

    local printf = function(...)
        if (self.logLevel > self.LOG_LEVEL_NONE) then
            print(string.format(...))
        end
    end

    local dprintf = function(...)
        if (self.logLevel > self.LOG_LEVEL_INFO) then
            dprint(string.format(...))
        end
    end

    local dprintf_ = function(...)
        dprint_(string.format(...))
    end

    local function dumpLog()
        if (logBuffer ~= "\n") then
            print(logBuffer:sub(3))

            -- Save to file
            local logFile = self.gltf_folderPath .. self.gltf_fileName .. ".log"
            local file, err = io.open(logFile, "w")
            if (file) then
                file:write(logBuffer:sub(3)) -- skip first \n
                file:close()
                printf("Log saved to: %s", logFile)
            else
                eprint("Error saving log file:", err)
            end

            logBuffer = "\n"
        end

        printf(" ----<<<---- glTF EXP: %s: [G%d][F%s%d/%d/%d][T%0.2fs] >> %s . %s  ----------//", self.APP_Version,
            self.GRID_DENSITY, (self.doFBF and "BF" or ""), startFrame, stopFrame,
            maxKeyedFrame, eTimeTot - sTimeTot, self.fileName, os.date())
    end

    local function ndx(jsVar)
        gIndexer = gIndexer + 1
        return (string.format("__SS_%09d__%s", gIndexer, jsVar))
    end

    local function ssRound(n, f)
        f = 10 ^ (f or 2)
        f = LM.Round(n * f) / f
        -- f = math.floor(n * f) / f
        return ((f)) -- was ti?
    end

    local function TableCopyDict(tablIn, tablOut) -- new or merge. shallow.
        tablOut = tablOut or {}
        for key, val in pairs(tablIn or {}) do
            tablOut[key] = val
        end
        return tablOut
    end

    local function DeepCopyDict(tablIn, tablOut) -- new or merge. deep.
        tablOut = tablOut or {}
        for key, val in pairs(tablIn or {}) do
            if type(val) == "table" then
                tablOut[key] = DeepCopyDict(val) -- Recursively copy nested tables
            else
                tablOut[key] = val               -- Copy primitive values
            end
        end
        return tablOut
    end

    local function dump(o, isSimple)
        if type(o) == 'table' then
            local s, si = '{', ""
            for k, v in pairs(o) do
                if type(k) ~= 'number' then
                    k = '"' .. k .. '"'
                end
                if (isSimple) then
                    si = si .. "," .. dump(v, isSimple)
                else
                    si = si .. "," .. k .. ":" .. dump(v, isSimple)
                end
            end
            return s .. si:sub(2) .. '}'
        else
            return tostring(o)
        end
    end

    -- -------------------------------------------------
    -- Run Dialog (after most Stat & pre-Dynam values are set)
    -- -------------------------------------------------
    local dlog = SS_glTFExportDialog:new(moho)
    if (dlog) then
        if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
            return
        end
    end

    -- Abandon if no folder
    if (self.gltf_folderPath_ == "") then
        eprint("Please save document before exporting")
        return false
    end

    -- reset timing (post)
    sTime, sTimeTot = 0, 0
    eTimeTot = 0
    startTime = os.clock()
    lastTime = startTime

    -- **************************************************
    -- Dynamic Recurring Values (post Dialog)
    -- **************************************************

    -- Get custom App vars
    self.Z_OFFSET = GetConfigInt("gltf_zOffset", self.gltf_zOffset_, self.MIN_GLTF_ZOFFSET, self.MAX_GLTF_ZOFFSET) *
        self.Z_OFFSETTER * (GetConfig("gltf_flipZOrder") and -1 or 1)

    self.GRID_DENSITY = GetConfigInt("gltf_gridDensity", self.gltf_gridDensity_, self.MIN_GLTF_GRID_DENSITY, self.MAX_GLTF_GRID_DENSITY)   -- How many polygons per 100 pixels
    self.SCALE_SIZE = GetConfigNum("gltf_scale", self.gltf_scale_, self.MIN_GLTF_SCALE, self.MAX_GLTF_SCALE) -- Rendered Image scaling factor (quality)
    self.noBones = false                                                                 -- Simulate Release all (no bones influence)
    self.noMesh = false                                                                   -- Only use Simple single bone grid meshing
    self.noWarp = false                                                                   -- Only use Simple multi-bone grid meshing (ignore warps)
    self.doSkinned = false                                                               -- Force Skinned Meshes (on 1-Bone Binds)
    self.doFBF = GetConfig("gltf_FBF")
    self.stepFBF = GetConfigInt("gltf_FBFStep", self.gltf_FBFStep_, self.MIN_GLTF_FBFSTEP, self.MAX_GLTF_FBFSTEP)

    self.doGLBFile = GetConfig("gltf_exportGLB")
    self.doGLTFFile = GetConfig("gltf_exportGLTF")

    self.doLogDelayed = GetConfig("gltf_logDelayed") -- get again (post Dialog)
    self.logLevel = GetConfig("gltf_logLevel", self.gltf_logLevel_)

    self.gltf_folderPath = GetConfig("gltf_folderPath", self.gltf_folderPath_)

    -- **************************************************
    -- Do the work
    -- **************************************************
    moho = moho ---@type MOHO.ScriptInterface
    if (moho.frame ~= frame00) then
        moho:SetCurFrame(frame00)
    end

    if mohodoc:CurrentDocAction() ~= "" then
        mohodoc:SetCurrentDocAction("") -- exit any action
        moho.layer:ActivateAction("")
    end

    local docWide = mohodoc:Width()
    local docHigh = mohodoc:Height()
    local halfWide = docWide / 2
    local halfHigh = docHigh / 2
    local docFps = mohodoc:Fps()
    local mohoDocName = mohodoc:Name()

    local boneKeyedFrames, boneKeyedFramesSorted = {}, {}
    local layerKeyedFrames, layerKeyedFramesSorted = {}, {}
    local layerVisibleFrames, layerAncestorType = {}, {}
    local layerVisibleNG = {}
    -- layerVisibleFramesSorted = {}  -- out #557016 (use dynam)
    local layerSwitchedFrames, InvBoneMap = {}, {}
    local boneJointMap, boneNameMap, ghostNodeMap = {}, {}, {}
    local allKeyedFrames, allKeyedFramesSorted = {}, {}
    -- pointMotionFrames holds the frames to which Mesh layers have point motion in particular actions
    -- The upmost layer owning the action
    local takeLayer = {}
    local takeNames, takeCount = {}, 0
    local layerIsEnabled, layerImages, skinRefs = {}, {}, {}
    -- Dictionary of Layers by UUID, representing if it is influenced by any bone
    local didBoneInfluence = {}
    -- Dictionary of Layers by UUID, representing which bones influence it
    local layerBoneInfluence = {}
    local bonesHasTrans = {}
    -- Dictionary of Layers by UUID, and Points by index, representing which bone influences it
    local layerPointInfluence = {}

    local docFrames = (stopFrame - startFrame)
    docFrames = (docFrames == 0) and 1 or docFrames
    local PIx2 = 2 * math.pi
    -- local fullPath, doc Path
    -- local file, cmd

    local function isSame(a, b, c, d) -- Close enough to be Zero diff ...
        b = b or 0
        c = c or 1e-6                 -- 0.000001
        -- if (not a) then
        --     print("isSame:: a is nil, b: ", b, " c: ", c, " d: ", d)
        -- end
        local r = math.abs(a - b) < c
        -- printf("isSame:: %s: %s, %s < %s ---> %s", d, a, b, c, r)
        return r
    end

    -- Create, Store and Return unique layer names
    local function GetUniqueLayerName(layer, isFile, sep)
        sep = sep or "__"
        local absLayerID = moho.document:LayerAbsoluteID(layer)
        local name = uniqueLayerNames[layer:UUID() .. sep]
        local absname

        if (not name) then
            if (isFile) then
                name = layer:Name():gsub("[^%w%s-]", "_")
            else
                name = layer:Name():gsub("[%c]", "_")
            end
            uniqueLayerNames[layer:UUID() .. sep] = name
        end
        absname = name .. string.format("%s%04d", sep, absLayerID)

        return absname, name
    end

    -- Create, Store and Return unique node names
    local function GetUniqueNodeName(_name)
        local name = _name
        if notUniqueNodeName[name] then
            while notUniqueNodeName[name] do
                notUniqueNodeName[name] = notUniqueNodeName[name] + 1
                name = _name .. "__" .. notUniqueNodeName[name]
            end
        else
            notUniqueNodeName[name] = 0
        end
        return name
    end

    local function GetAllLayersVisibility()
        -- Ignore childs of MaskedGroups
        local function GetLayerVisibility(thisLayer, params)
            local thisLayerUUID = thisLayer:UUID()
            local vecLayer = moho:LayerAsVector(thisLayer)
            local ancestorType = params.ancestor_type or self.PARENTTYPE_GROUP

            -- todo: Check that IsEditOnly is exclusively for WarpLayers
            layerIsEnabled[thisLayerUUID] = thisLayer:IsVisible() and not thisLayer:IsEditOnly() and
                not (vecLayer and vecLayer:IsWarpLayer())
            if (layerIsEnabled[thisLayerUUID]) then -- # 5507 tighten checks
                layerByUUID[thisLayerUUID] = thisLayer
                layerAncestorType[thisLayerUUID] = ancestorType

                -- dprintf_("Layer %s (%s) Visibility: %s", thisLayer:Name(), thisLayerUUID, layerIsEnabled[thisLayerUUID] and "Visible" or "Hidden")
                -- Also gather Actions 
                for iAction = 0, thisLayer:CountActions() - 1 do
                    local actionName = thisLayer:ActionName(iAction)
                    if (actionName ~= self.DEFAULT_TAKE) and (not thisLayer:IsSmartBoneAction(actionName)) and
                        (thisLayer:ActionDuration(actionName) > 0) and (not actionName:find("B%d%d?%d?")) then
                        actionsDuration[actionName] = math.max(actionsDuration[actionName] or -1,
                            thisLayer:ActionDuration(actionName))
                        takeLayer[actionName] = takeLayer[actionName] or thisLayerUUID
                    elseif thisLayer:IsSmartBoneAction(actionName) then
                        smartActions[actionName] = true -- store Smart Actions
                    end
                end

                local groupLayer = thisLayer:IsGroupType() and moho:LayerAsGroup(thisLayer)
                if groupLayer and layerIsEnabled[thisLayerUUID] then -- #5507 tighten checks
                    local thisAncestorType = ((thisLayer:LayerType() == MOHO.LT_SWITCH) or
                            (ancestorType == self.PARENTTYPE_SWITCH)) and self.PARENTTYPE_SWITCH or
                        self.PARENTTYPE_GROUP

                    -- Gather VGroupian data
                    local boneLayer = moho:LayerAsBone(thisLayer)
                    local skel = boneLayer and boneLayer:Skeleton()
                    local boneCount = skel and skel:CountBones() or 0
                    local isBoneLayer = boneCount > 0
                    -- local vGroupCount      = skel and skel:CountGroups() or 0
                    -- local isVGroup         = boneCount > 1 and vGroupCount > 0

                    -- Pupoulate Parent Child table + prep Scaled Bones table
                    if isBoneLayer then
                        bonesChilds[thisLayerUUID] = {}
                        bonesScaled[thisLayerUUID] = {}
                        local boneChilds = bonesChilds[thisLayerUUID]
                        local boneScaled = bonesScaled[thisLayerUUID]
                        for iBone = 0, boneCount - 1 do
                            local bone = skel:Bone(iBone)
                            if bone.fParent > -1 then
                                boneChilds[bone.fParent] = boneChilds[bone.fParent] or {}
                                table.insert(boneChilds[bone.fParent], iBone)
                            end

                            boneScaled[iBone] = {
                                whens = {},
                                is_scaled = false,
                                anti_scaled = false,
                                is_pinned = false,
                                parentID = bone.fParent,
                                is_selected = bone.fSelected,
                                name = bone:Name()
                            }
                        end
                        -- dprintf_(" Bone Lay Childs: %s", dump(boneChilds))
                    end

                    -- for iGroup = 0, vGroupCount - 1 do
                    --     local vGroup = skel:Group(iGroup)
                    --     dprintf("vGroup: %d:%s - [%s]: active bone: %s", iGroup, vGroup:Name(), vGroup.fEnabled and "Enabled" or "Disabled",
                    --         vGroup:ActiveBone() and vGroup:ActiveBone():Name() or "<None>")
                    --     local activeBone = vGroup:ActiveBone()
                    --     for iBone = 0, vGroup:CountBones() - 1 do
                    --         local bone = vGroup:Bone(iBone)
                    --         dprintf("  vgBone: %d:%s %s", iBone, bone:Name(), bone == activeBone and "⭐" or "")
                    --     end
                    -- end

                    -- moho:LayerAsGroup(thisLayer)
                    if (groupLayer:GetGroupMask() == MOHO.GROUP_MASK_NONE) then
                        for j = 0, groupLayer:CountLayers() - 1 do
                            GetLayerVisibility(groupLayer:Layer(j), {
                                ancestor_type = thisAncestorType
                            })
                        end
                    end
                end
            end
        end

        for i = 0, moho.document:CountLayers() - 1 do
            GetLayerVisibility(moho.document:Layer(i), {
                ancestor_type = self.PARENTTYPE_ROOT
            })
        end

        -- #550727 Some Smart Action names can also be listed as non-Smart in other Layers
        -- So, if ANY layer lists a name as Smart, then it needs to be removed from the Action TAKE list
        for name, _ in pairs(smartActions) do
            actionsDuration[name] = nil -- remove
        end

        -- Sort Layer Actions
        actionsDuration[self.DEFAULT_TAKE] = stopFrame
        for takeName, _ in pairs(actionsDuration) do
            table.insert(takeNames, takeName)
            maxKeyedFrame = math.max(maxKeyedFrame, actionsDuration[takeName])
            dprintf("Action Take: %s - #%d", takeName, actionsDuration[takeName])
        end
        takeCount = #takeNames
    end

    local function RenderImage(moho, thisLayer)
        thisLayer = thisLayer ---@type MOHO.MohoLayer
        local img = {}
        local execFrameOffset = thisLayer:TotalTimingOffset()

        if ((not layerIsEnabled[thisLayer:UUID()]) or                                                                      -- #5507 redundant: or thisLayer:IsEditOnly()
                ((not thisLayer.fVisibility:GetValue(execFrameOffset)) and (thisLayer.fVisibility:CountKeys() == 1))) then -- TODO check Animated if ever diff from 0
            return
        end

        local thisName = GetUniqueLayerName(thisLayer, "_")
        local _, layerFName = GetUniqueLayerName(thisLayer)
        local imgFileName = layerFName .. "_" .. thisLayer:UUID()        -- .. randomName
        local folder = self.gltf_folderPath .. self.fileName .. "__gltf" -- todo get self.gltf_folderPath
        local path = folder .. "/" .. imgFileName .. ".png"              -- put in subfolder

        -- ReRender image/s if gltf_render is set (not - or 1), or if set to 1 (render layer, or group)
        local configRender = GetConfig("gltf_render")
        local render_glTF = HasUserTag(thisLayer, "gltf_render") or
            (configRender and ((ti(configRender) ~= 1) or ((ti(configRender) == 1) and
                (thisLayer == moho.layer or thisLayer:IsAncestorSelected() or
                    thisLayer:SecondarySelection()))))
        local doRender = render_glTF or not os.rename(path, path)             -- Render image if Set (or if not exist)

        local imageMargin = GetUserTagInt(thisLayer, "gltf_margin", 1, 1, 99) -- safe area around image (used cache border size) #550316
        local localScale = GetUserTagNum(thisLayer, "gltf_scale", self.gltf_scale_, self.MIN_GLTF_SCALE,
            self.MAX_GLTF_SCALE, true)                                        -- relative (i.e. this * global). if -ve then absolute (i.e. this)

        -- printf("Render Image: %s - r:%s, rrG:%s, rrC:%s", thisLayer:Name(), doRender, self.gltf_render, configRender)

        local bbox, bboxRaw = LM.BBox:new_local(), LM.BBox:new_local()
        local meshLayer = moho:LayerAsVector(thisLayer)
        local mesh = meshLayer and meshLayer:Mesh()

        if (mesh and (mesh:CountShapes() > 0)) then -- shapes can be fatter than points HxW (i.e. 45deg Elipse)
            for iShape = 0, mesh:CountShapes() - 1 do
                local shape = mesh:Shape(iShape)
                bbox:AccumulateBBox(shape:ShapeBounds())
            end
        else
            -- GetGroupBounds(bbox, thisLayer) -- #550326 Now Simple AccumulateBBox NR
            bbox:AccumulateBBox(thisLayer:Bounds(frame00))
        end
        bbox.fMin.z, bbox.fMax.z = 0, 0
        bboxRaw:AccumulateBBox(bbox)

        img.preX, img.preY = bboxRaw.fMin.x, bboxRaw.fMin.y
        img.preZ = 0
        img.preW = bboxRaw.fMax.x - bboxRaw.fMin.x
        img.preH = bboxRaw.fMax.y - bboxRaw.fMin.y
        local cenRaw = bboxRaw:Center() -- nouse #550224
        img.pixPreW = (img.preW * halfHigh)
        img.pixPreH = (img.preH * halfHigh)

        dprint(
            ("    IMG pre [%s] min: %.4f, %.4f, %.4f - bbmax: %.4f, %.4f (cen: %.2f, %.2f, %.2f) -- wh[%.0f, %.0f] 2DMX: %.2f")
            :format(
                layerFName, img.preX, img.preY, img.preZ, img.preX + img.preW, img.preY + img.preH, cenRaw.x, cenRaw.y,
                cenRaw.z, img.pixPreW, img.pixPreH, bbox:MaxDimension2D()))

        -- #550317 add /2
        img.rawX, img.rawY = bboxRaw.fMin.x / 2, bboxRaw.fMin.y / 2
        img.rawZ = 0
        img.rawW = (bboxRaw.fMax.x - bboxRaw.fMin.x) / 2
        img.rawH = (bboxRaw.fMax.y - bboxRaw.fMin.y) / 2

        if (math.abs(img.rawW) == 2000000) then -- empty layer/s?
            dprint(" !! Nowt doing... 2M wide")
            return
        end

        -- dprint(("    ^IMG pst [%s] min: %.4f, %.4f, %.4f - bbmax: %.4f, %.4f, %.4f  2DMX: %.2f"):format(layerFName, bbox.fMin.x, bbox.fMin.y, bbox.fMin.z, bbox.fMax.x, bbox.fMax.y, bbox.fMax.z, bbox:MaxDimension2D()))
        -- Sanity
        if (bbox:MaxDimension2D() > 2000) then -- >1000 x high?
            return
        end

        -- bot left location in glTF (rel to height)
        img.x, img.y, img.z = bbox.fMin.x / 2, bbox.fMin.y / 2, 0
        img.w = ((bbox.fMax.x - bbox.fMin.x) / 2) -- + 4
        img.h = ((bbox.fMax.y - bbox.fMin.y) / 2) -- + 4

        -- #SC540907 - is LLX/Y/Z just PoseTrans raw? and PT /2?
        img.invX, img.invY, img.invZ = 0, 0, 0
        img.poseTrans = thisLayer.fTranslation:GetValue(frame00)
        img.llx, img.lly, img.llz = img.poseTrans.x, img.poseTrans.y, img.poseTrans.z
        img.poseTrans.x, img.poseTrans.y = img.poseTrans.x / 2, img.poseTrans.y / 2 -- was /4 with MTX Trans #550319
        img.poseTrans.z = self.doPoseZ and (-img.poseTrans.z / 2) or 0              -- 2 wid half camZ

        -- dprint(("    IMG trns2 [%s] pre: %.4f, %.4f, %.4f - pst: %.4f, %.4f, %.4f"):format(layerFName, preMTX.x, preMTX.y, preMTX.z, img.poseTrans.x, img.poseTrans.y, img.poseTrans.z))

        img.pixX = halfWide + (bbox.fMin.x * halfHigh)
        img.pixY = halfHigh - (bbox.fMax.y * halfHigh)
        img.pixW = LM.Round((bbox.fMax.x - bbox.fMin.x) * halfHigh)
        img.pixH = LM.Round((bbox.fMax.y - bbox.fMin.y) * halfHigh)
        -- dprint(("    Pix [%s] xy: %.0f, %.0f  wh: %.0f, %.0f"):format(layerFName, img.pixX, img.pixY, img.pixW, img.pixH))

        ------
        local mesh3D = MOHO.M_Mesh3D:new_local()
        local layerWide = bbox.fMax.x - bbox.fMin.x -- no rounding
        local layerHigh = bbox.fMax.y - bbox.fMin.y
        -- local layerRatio                 = layerWide / layerHigh
        -- local wideAspect                 = layerWide >= layerHigh
        local layerPixWide = layerWide * halfHigh
        local layerPixHigh = layerHigh * halfHigh

        local scale = ((localScale >= 0) and (self.SCALE_SIZE * localScale) or math.abs(localScale))

        local cacheBBox = thisLayer:BoundsForCaching(frame00)
        img.cx, img.cy, img.cz = cacheBBox.fMin.x / 2, cacheBBox.fMin.y / 2, 0
        img.cw = (cacheBBox.fMax.x - cacheBBox.fMin.x) / 2
        img.ch = (cacheBBox.fMax.y - cacheBBox.fMin.y) / 2

        local cachePix = {}
        cachePix.wide = (cacheBBox.fMax.x - cacheBBox.fMin.x) * halfHigh
        cachePix.high = (cacheBBox.fMax.y - cacheBBox.fMin.y) * halfHigh

        cachePix.ox = (cachePix.wide - img.pixPreW) / 2 -- (was: -layerPixWide)
        cachePix.oy = (cachePix.high - img.pixPreH) / 2

        local ratio = math.max(img.pixPreW, img.pixPreH) / math.max(cachePix.wide, cachePix.high)
        local factor = math.max(cachePix.wide, cachePix.high) /
            math.max(img.pixPreW, img.pixPreH) -- / math.max(layerPixWide, layerPixHigh)

        local outPix = {}
        outPix.ox, outPix.oy = (cachePix.ox * ratio * factor), (cachePix.oy * ratio * factor)
        outPix.w = (cachePix.wide * ratio * factor) -- wideAspect and newMax or
        outPix.h = (cachePix.high * ratio * factor) -- wideAspect .. and or newMax

        -- TextCoords Offsets (0-1)
        img.tcOffX, img.tcOffY = (outPix.ox - imageMargin) / outPix.w,
            (outPix.oy - imageMargin) /
            outPix.h -- #530313 ?try -1 for pad
        -- img.tcWarpOffX, img.tcWarpOffY = 0, 0
        img.tcScaleW = (img.pixPreW + imageMargin + imageMargin) / cachePix.wide
        img.tcScaleH = (img.pixPreH + imageMargin + imageMargin) / cachePix.high -- was: layerPixHigh

        outPix.iw, outPix.ih = LM.Round(outPix.w - (outPix.ox * 2)), LM.Round(outPix.h - (outPix.oy * 2))
        outPix.ox, outPix.oy = LM.Round(outPix.ox), LM.Round(outPix.oy)
        cachePix.ox, cachePix.oy = LM.Round(cachePix.ox), LM.Round(cachePix.oy)
        outPix.w, outPix.h = LM.Round(outPix.w), LM.Round(outPix.h)
        layerPixWide = LM.Round(layerPixWide)
        layerPixHigh = LM.Round(layerPixHigh)

        if (doRender) then
            -- Render Layer Image
            local gridDensity = GetUserTagInt(thisLayer, "gltf_gridDensity", self.GRID_DENSITY, self.MIN_GLTF_GRID_DENSITY,
                self.MAX_GLTF_GRID_DENSITY)
            local polyDensity = 1000.0/gridDensity -- polygon resolution per 1000 pixels

            local renderOptions = MOHO.MohoLayerRenderOptions:new_local()
            renderOptions.mesh = mesh3D
            renderOptions.polyDensity = polyDensity
            renderOptions.minDimension = math.min(layerPixWide, layerPixHigh) * scale
            renderOptions.polyCountX = 0
            renderOptions.polyCountY = 0
            renderOptions.trimResult = false
            local renderedOK = thisLayer:RenderLayerImage(renderOptions)
            if renderedOK then
                local imgPath = renderOptions.imagePath

                img.mesh3D = (mesh3D and mesh3D:CountPoints() > 0) and mesh3D

                -- Create sub-folder for .gltf images (could stick in .bin?)  todo
                local ok, err, code = os.rename(folder, folder)
                if ((not ok) and (code ~= 13)) then
                    LM.CreateDir(folder)
                end

                local imgPathNR = path

                -- dprintf_("  imgPath: ..%s --> %s", imgPath:sub(-10), imgPathNR)
                local ok, err, code = os.remove(imgPathNR) -- move old (lazy rename)
                local ok, err, code = os.rename(imgPath, imgPathNR)
            else
                dprintf("SS_glTFExport: Error: No Path (No Img)")
            end
        end

        img.thisName = thisName
        img.layerFName = layerFName
        img.filename = ("%s__gltf/%s"):format(self.fileName, imgFileName)

        layerImages[thisLayer:UUID()] = img
        return img
    end -- << Render Image

    -- Ref (derived from): https://automaticaddison.com/how-to-convert-euler-angles-to-quaternions-using-python/
    local function GetQuaternion(x, y, z)
        local sin_x_2, cos_x_2 = math.sin(x / 2), math.cos(x / 2)
        local sin_y_2, cos_y_2 = math.sin(y / 2), math.cos(y / 2)
        local sin_z_2, cos_z_2 = math.sin(z / 2), math.cos(z / 2)
        local qx = sin_x_2 * cos_y_2 * cos_z_2 - cos_x_2 * sin_y_2 * sin_z_2
        local qy = cos_x_2 * sin_y_2 * cos_z_2 + sin_x_2 * cos_y_2 * sin_z_2
        local qz = cos_x_2 * cos_y_2 * sin_z_2 - sin_x_2 * sin_y_2 * cos_z_2
        local qw = cos_x_2 * cos_y_2 * cos_z_2 + sin_x_2 * sin_y_2 * sin_z_2
        -- dprintf("  Quat: %03.0f° == x%.3f, y%.3f, z%.3f, w%.3f", math.deg(z), table.unpack({ qx, qy, qz, qw }))
        return {
            x = qx,
            y = qy,
            z = qz,
            w = qw
        }, { qx, qy, qz, qw } -- dict, array
    end

    -- Get actual values at keys
    local function GetAnimValuesAtKeys(moho, thisLayer, animChannel, callback, pparams)
        pparams = pparams or {}
        local takeName = pparams.takeName                                      -- or self.DEFAULT_TAKE fail if miss
        local isMainline = (takeName == self.DEFAULT_TAKE)
        local animWhens = self.doFBF and allKeyedFramesSorted or pparams.whens -- override Whens for full FBF export
        local animChanValues = pparams.chanValues
        local isSwitched = pparams.is_switched
        -- dprint_(animWhens and (#animWhens - 1) or #boneKeyedFramesSorted, pparams.boneNode and pparams.boneNode.name)
        local keyCount = animWhens and (#animWhens - 1) or
            0 -- (not animChannel:IsMuted() and (animChannel:CountKeys() - 1) or -1)
        local _keyTimeVals, when = {}, 0
        local hasChans, _keyIntrp
        local _timeAdj = -startFrame -- start at Frame 1
        local params = {
            has_parent = thisLayer:Parent(),
            layerName = pparams.layerName,
            pose = pparams.pose,
            mtx = pparams.mtx,
            boneNode = pparams.boneNode,
            angle = pparams.angle,
            rotZ = pparams.rotZ,
            is_bound = pparams.is_bound,
            is_skinned = pparams.is_skinned
        }
        local isBoneTrans = (pparams.trans_type == self.TRANSTYPE_BONE)

        if (#animWhens > 0) then
            if (isBoneTrans) then
                -- print(("Get AnimValuesAt Keys::keyCount: [%s: %s] #%d ... bid %s"):format(thisLayer:Name(), chanName, keyCount + 1, pparams.boneID))
                -- pdump(animChanValues[thisLayer:UUID()][pparams.boneID])
                -- dprint("** Get animChanValues[thisLayer:UUID()][pparams.boneID]: ", ts(animChanValues[thisLayer:UUID()][pparams.boneID]))
                hasChans = animChanValues and animChanValues[thisLayer:UUID()] and
                    animChanValues[thisLayer:UUID()][pparams.boneID] and not animChannel:IsMuted()
                params.oriX = pparams.oriX
                params.oriY = pparams.oriY
            else
                hasChans = animChanValues and
                    (animChanValues[thisLayer:UUID()]) -- and not animChannel:IsMuted()) --#0716 SwitchSubLayer always On
            end
            if hasChans then
                -- ddump_(animChanValues[thisLayer:UUID()])
                -- dprint_(("Get AnimValuesAt Keys::keyCount: [%s: %s] #%d  ex: %d  >  en: %d. aw: %s"):format(thisLayer:Name(), chanName, keyCount + 1, startFrame,
                --     stopFrame, animWhens and table.concat(animWhens, ",") or "#0"))
            end

            local minCount = isSwitched and -1 or 0
            if hasChans then
                if (keyCount > minCount) then
                    local function GetKeyTimeValue(_when)
                        local animChanValue
                        if (isBoneTrans) then
                            animChanValue = animChanValues[thisLayer:UUID()][pparams.boneID][_when]
                        else
                            animChanValue = animChanValues[thisLayer:UUID()][_when]
                        end
                        if (animChanValue ~= nil) then
                            table.insert(_keyTimeVals, {
                                time = (_when + _timeAdj) / docFps, -- time = 0,
                                val = callback(animChanValue, params),
                                intrp = animChannel:GetKeyInterpMode(_when)
                            })
                        end
                    end

                    params.when = startFrame
                    GetKeyTimeValue(startFrame)
                    -- print(("ValuesAtWhens ([%s], [%s]);"):format(startFrame, animChanValues[thisLayer:UUID()][startFrame].x))
                    -- print(("ValuesAtTimes ([%s], [%s]);"):format(_keyTimeVals[#_keyTimeVals].time, _keyTimeVals[#_keyTimeVals].val.x))
                    for iKey = 0, keyCount do
                        when = (animWhens[iKey + 1])
                        if (when > startFrame) and ((not isMainline) or (when < stopFrame)) then
                            _keyIntrp = animChannel:GetKeyInterpMode(when)
                            -- TODO -- could get messed up if contolled bones, or nokey origially etc.
                            params.when = when
                            GetKeyTimeValue(when)
                            -- print(("ValuesAtTimes ([%s], [%s]);"):format(_keyTimeVals[#_keyTimeVals].time, _keyTimeVals[#_keyTimeVals].val.x))
                            -- print(("ValuesAtWhens ([%s], [%s]);"):format(when, animChanValues[thisLayer:UUID()][when].x))
                        end
                    end

                    if isMainline then
                        params.when = stopFrame
                        GetKeyTimeValue(stopFrame)
                        -- print(("ValuesAtTimes ([%s], [%s]);"):format(_keyTimeVals[#_keyTimeVals].time, _keyTimeVals[#_keyTimeVals].val))
                        -- print(("ValuesAtWhens ([%s], [%s]);"):format(stopFrame, animChanValues[thisLayer:UUID()][stopFrame].x))
                    end
                end
            end
            table.sort(_keyTimeVals, function(lhs, rhs)
                return (lhs.time < rhs.time)
            end)
        end
        return _keyTimeVals
    end

    local function ExportGLTF()
        moho = moho ---@type MOHO.ScriptInterface
        if not doRenderLayer then
            eprint("!! Renderer - layer:RenderLayerImage Not Found !!")
            return false
        end

        math.randomseed(os.time())
        math.random();
        math.random();
        local gltffile, gltfFilePath
        self.fileStub = ".gltf"            -- self.doFBF and "__fbf.gltf" or ".gltf"
        self.fileName = self.gltf_fileName -- mohoDocName
        -- self.doc Name, _ = fileName:match "^(.*)%.([^%.]*)$"

        printf("\n=---------= glTF Export =---------- [ " .. self.fileName .. " . " .. os.date() ..
            " ] ----------->>>----------\n")

        -- doc Path = string.sub(fullPath, 1, (string.len(fullPath) - string.len(fileName)))
        gltfFilePath = self.gltf_folderPath .. self.fileName .. self.fileStub
        if (not self.doGLTFFile) then
            gltfFilePath = gltfFilePath .. ".temp"
        end
        sTime = os.clock()
        sTimeTot = sTime
        gltffile = io.open(gltfFilePath, "w")
        if (not gltffile) then
            eprint("Could not Write to glTF file: ", (gltfFilePath))
            return
        end

        -- TODO -- Only Write to file if any Meshes etc. exist / use File Buffer
        local doStop = self.doStopFrame or self.doFBF
        local exportNode, nodesNode, sceneNodes, ghostsNode = {}, {}, {}, {}
        local extrasNode = {
            genDate = os.date("%Y-%m-%d %H:%M:%S"),
            mohoDoc = mohoDocName,
            mohoFps = docFps,
            -- title   = "", --config
            comment = self.gltf_comment,
            smartBones = {}
            -- docWide = ti(docWide),
            -- docHigh = ti(docHigh)
        }

        local imagesNode, texturesNode, materialsNode, meshesNode = {}, {}, {}, {}
        local buffersNode, buffviewsNode, accessorsNode, bufferData = {}, {}, {}, ""
        local zOffset, animByteOffset, jointByteOffset, weightByteOffset = 0.0, 0, 0, 0
        local geomIndxByteOffset, geomPosByteOffset, geomTxtrByteOffset, morphByteOffset = 0, 0, 0, 0
        local geometryData, animationsData, jointsData, invBindsData = {}, {}, {}, {}
        -- A dictionary containing morph target animation data for each action, indexed by the action name
        local morphAnimationData = {}
        -- A dictionary containing a morph target and its last frame, indexed by the warpLayer UUID
        local layerMorphTargets = {}
        local animTakesNode, animTakesData, invBindsABSData = {}, {}, {}
        local layerTranslate, layerRotate, layerScale, layerVisible = {}, {}, {}, {}
        local layerHFlip, layerVFlip, layerSwitch, layerFauxVisible = {}, {}, {}, {}
        local boneEndFlip, boneSideFlip, boneVGroup, vitruvianVisible = {}, {}, {}, {}
        local boneTranslate, boneRotate, boneScale, tempScale = {}, {}, {}, {}
        local jointNodeMap, skinsNode, invBindAccessorRef = {}, {}, -1

        local function AddNode(parent, label, extras)
            extras = extras or {}
            local node = {
                [ndx("name")] = label
            }
            table.insert(parent, node)
            for var, val in pairs(extras) do
                node[var] = val
            end
            return node
        end

        local function AddBuffer(label)
            local extras = {}
            extras.uri = ""
            extras.byteLength = -1
            return AddNode(buffersNode, label, extras)
        end

        local function AddBufferView(label, extras)
            extras = extras or {}
            extras.buffer = #buffersNode - 1
            extras.byteOffset = extras.byteOffset or -1
            extras.byteLength = -1
            return AddNode(buffviewsNode, label, extras)
        end

        local function AddAccessor(label, dataCount, byteOffset, dataType, dataQuantity, extras)
            -- printf("AddAccessor: %s #%d", label, dataCount)
            extras = extras or {}
            local dataWidth = self.DATA_WIDTHS[dataType]
            local accessorNode = {
                [ndx("name")] = label,
                bufferView = -1,
                byteOffset = byteOffset,
                componentType = dataType,
                count = dataCount,
                type = dataQuantity
            }
            for var, val in pairs(extras) do
                accessorNode[var] = val
            end
            table.insert(accessorsNode, accessorNode)

            return (byteOffset + (dataWidth * dataCount * self.QUANTITY_WIDTHS[dataQuantity]))
        end

        ----------------------------------------
        -- = Transform Callbacks
        ----------------------------------------

        local callbackLayerTransXYZ = function(val, params)
            -- params.layer = _layer ---@type MOHO.MohoLayer
            local pose = params.pose or {
                x = 0,
                y = 0,
                z = 0,
                llx = 0,
                lly = 0,
                llz = 0,
                invX = 0,
                invY = 0,
                invZ = 0
            } -- Pose offest
            local _xyz = {}
            -- dprint(("xy: %.3f, %.3f\t llxy: %.3f, %.3f ppTxy %.3f, %.3f  ib:%s"):format(val.x, val.y, params.pose.llx, params.pose.lly, pose.poseTrans.x,
            --     pose.poseTrans.y, params.is_bound))

            if (params.is_skinned) then -- #550402 omit PoseTrans (keep inv B) if 1Bo bind
                -- or (isSame(pose.poseTrans.x) and isSame(pose.poseTrans.y) and isSame(pose.poseTrans.z)) then --#530331 ad Z
                -- dprint("  cLT: Is Bound or Same")
                _xyz.x = (val.x - pose.llx) / 2 + pose.invX
                _xyz.y = (val.y - pose.lly) / 2 + pose.invY
                _xyz.z = (val.z - pose.llz) / 2 + pose.invZ
            elseif (params.is_bound) then -- 1 Bone Bind (omit invB)
                -- dprint("  cLT: Is Bound or Same")
                _xyz.x = (val.x - pose.llx) / 2 + pose.oriX
                _xyz.y = (val.y - pose.lly) / 2 + pose.oriY
                _xyz.z = (val.z - pose.llz) / 2
            else
                -- #SC540907. #550324 add invX ... for allowed ani Layer with 1Bone
                -- dprint("  cLT: NOT Is Boned or Same")
                _xyz.x = (val.x - pose.llx) / 2 + pose.poseTrans.x + pose.invX
                _xyz.y = (val.y - pose.lly) / 2 + pose.poseTrans.y + pose.invY
                _xyz.z = (val.z - pose.llz) / 2 + pose.poseTrans.z + pose.invZ

                -- pos:Set(img.x - img.poseTrans.x, img.y - img.poseTrans.y)
            end

            -- _xyz.z = 0 -- todo #SC540917

            -- else
            --     _xyz.x = ssRound(halfHigh * val.x) + halfWide
            --     _xyz.y = ssRound(halfHigh * -val.y) + halfHigh
            --     _xyz.z = 0
            -- end
            -- _xy.x = _xy.x + _origin X Y.x
            -- _xy.y = _xy.y + _origin X Y.y
            return (_xyz)
        end

        local callbackLayerRotation = function(val, params)
            return val
        end

        local callbackLayerScale = function(val, params)
            return val
        end

        local callbackLayerVisibility = function(val, params)
            return val and 1 or 0
        end

        local callbackBoneTransXY = function(val, params)
            local _xyz = {}

            -- #550802 origin
            if not params.boneNode.has_parent then
                -- dprintf("  cbBTXY [%s] no par, v: %.3f, %.3f -- o: %.3f, %.3f", params.boneNode.name, val.x, val.y, params.oriX, params.oriY)
                _xyz.x = val.x / 2 - params.oriX
                _xyz.y = val.y / 2 - params.oriY
            else
                _xyz.x = val.x / 2
                _xyz.y = val.y / 2
            end
            _xyz.z = 0 -- unused

            return (_xyz)
        end

        local callbackBoneRotation = function(val, params)
            -- print("[cbBR] ... ", params.boneNode.name, " #", params.when)
            local angle = val --- params.boneNode.poseR --#550724 out
            return angle
        end

        local callbackBoneScale = function(val, params)
            local boneNode = params.boneNode
            local thisBone = boneNode.bone
            local scaleMode = boneNode.scaleMode -- 0 = STRETCH, 1 = UNIFORM, 2 = SQUASH
            local isUniform = boneNode.is_uniform
            local isLinear = (scaleMode == self.STRETCH_LINEAR)
            local doAntiScale = boneNode.anti_scaled
            local parentNode = boneNode.parentNode
            local when = params.when

            local squashFactor = (isUniform or isLinear) and 1 or thisBone.fSquashStretchScaling

            local upX = (parentNode and parentNode.scaled[when] and parentNode.scaled[when].x) or 1
            local upY = (parentNode and parentNode.scaled[when] and parentNode.scaled[when].y) or 1
            -- dprintf_("  cbBS [%s] @ %d sm: %d, isUni: %s, pNode: %s, %d, upX: %.2f, upY: %.2f", boneNode.name, when, scaleMode, isUniform, parentNode,
            --     boneNode.parentID, upX, upY)
            local ax, ay = 1 / upX, 1 / upY -- anti-Scale (inverse of parent scale)
            local sx, sy = val.myScale, 1   -- for Linear
            local x, y, z = 1, 1, 1         -- default

            if isUniform then
                sy = sx
            elseif (scaleMode == self.STRETCH_SQUASH) then -- TODO
                sy = 1 / (sx * squashFactor)
            else -- treat as Linear (if Linear or Unknown)
                -- NOP
            end

            -- Set rotation vector based on bone angle
            local angle = (val.angle % PIx2) -- thisBone.fAnimAngle:GetValue(startedFrame)
            -- if boneNode.has_parent and (ax ~= 1 or ay ~= 1) and (angle ~= 0) then

            -- local parentBone = boneNode.parentNode.bone
            -- angle = -(val.angle % PIx2) -- (thisBone.fAnimAngle:GetValue(startedFrame) or 0)

            -- -- if (angle ~= 0) then
            -- local cosA, sinA = math.cos(angle), math.sin(angle)
            -- -- x, y = (x * cosA - y * sinA), (x * sinA + y * cosA)
            -- ax, ay = math.abs((ax * cosA - ay * sinA)), math.abs((ax * sinA + ay * cosA))
            -- -- end

            local angleDeg = math.deg(angle)
            if not boneNode.is_pinned then
                if not (isSame(ax, 1) and isSame(ay, 1)) then
                    -- dprintf("  cbBS [%s] @ %d doAntiScale: %s, ax: %.2f, ay: %.2f, angle: %.2f°", boneNode.name, when, doAntiScale, ax, ay, angleDeg)
                    if ((angleDeg > 45) and (angleDeg < 135)) or ((angleDeg > 225) and (angleDeg < 315)) then
                        ax, ay = ay, ax
                        -- sx, sy = sy, sx
                    end
                end
                x = ax * sx
                y = ay * sy
            else                      -- sep nodes (pinned)
                if (doAntiScale) then -- anti node scale
                    -- dprintf("  cbBS [%s] @ %d doAntiScale: %s, ax: %.2f, ay: %.2f", boneNode.name, when, doAntiScale, ax, ay)
                    x = ax
                    y = ay
                else -- norm node scale
                    -- dprintf("  cbBS [%s] @ %d doAntiScale: %s, ax: %.2f, ay: %.2f", boneNode.name, when, doAntiScale, ax, ay)
                    x = sx
                    y = sy
                end
            end

            boneNode.scaled[when] = {
                x = sx,
                y = sy
            }
            -- if boneNode.is_select and (startedFrame == 0 or when == startedFrame) then
            --     local prefix = doAntiScale and "~" or ""
            --     dprintf_("  BoneScaled %s :: %s [%s]: x:%.3f, y:%.3f, sm: %d, sqf: %.3f -- %.2f° PINN: %s, FLIP: %s, ANTI: %s", params.layerName,
            --         prefix .. boneNode.name, scaleModeStr, x, y, scaleMode, squashFactor, math.deg(angle), boneNode.is_pinned, flipped, doAntiScale)
            -- end
            return {
                x = x,
                y = y,
                z = z
            }
        end

        -- #550724 swapped (H/V)
        local callbackBoneEndFlip = function(val, params)
            return val and {
                x = -1,
                y = 1,
                z = 1
            } or {
                x = 1,
                y = 1,
                z = 1
            }
        end
        local callbackBoneSideFlip = function(val, params)
            return val and {
                x = 1,
                y = -1,
                z = 1
            } or {
                x = 1,
                y = 1,
                z = 1
            }
        end

        -- Interpolate Euler angles
        local function EulerInterp(e1, e2, mult)
            return {
                x = (e1.x + ((e2.x - e1.x) * mult)),
                y = (e1.y + ((e2.y - e1.y) * mult)),
                z = (e1.z + ((e2.z - e1.z) * mult))
            }
        end

        ----------------------------------------
        -- = Some utils
        -- todo: review where to move this, and which functions cover it
        ----------------------------------------

        -- todo Layer Sequence offset, end @ lastFrame (not last KF)
        local function GetKeyedFrames(thisLayer, takeName, chanStart, chanEnd, keyedFrames, params)
            -- print("Get KeyedFrames: ", thisLayer:Name())
            local isMainline = takeName == self.DEFAULT_TAKE
            local _keyIntrp
            local interp = MOHO.InterpSetting:new_local()
            local chInfo = MOHO.MohoLayerChannel:new_local()
            local thisKeyedFrames = {}
            local iCount = 0
            local isSwitch = params.is_switch
            local poseOnly = params.pose_only

            if (poseOnly and 1) then
                iCount = iCount + 1
                thisKeyedFrames[zero10M] = true
                -- allKeyedFrames[frame00] = true
                -- dprint("Pose Got KeyedFrame 00: ", thisLayer:Name(), #allKeyedFrames, #thisKeyedFrames)
            else
                if (not self.doFBF) then -- or (not isMainline) or params.skip_full then --#550810 othrs out
                    -- dprintf("CYC Get Keyed..Frames: ", thisLayer:Name(), " @ ", takeName)
                    for i = 0, thisLayer:CountChannels() - 1 do
                        thisLayer:GetChannelInfo(i, chInfo)
                        if (chInfo.channelID >= chanStart) and (chInfo.channelID < chanEnd) and
                            (chInfo.subChannelCount > 0) then
                            for j = 0, chInfo.subChannelCount - 1 do
                                local subChannel = thisLayer:Channel(i, j, moho.document)
                                local keyCount = subChannel:CountKeys() - 1
                                if (keyCount > 0) and not subChannel:IsMuted() then
                                    for iKey = 0, keyCount do
                                        local when = subChannel:GetKeyWhen(iKey)
                                        if (when >= startFrame) then -- frame00
                                            if (isMainline) then
                                                when = LM.Clamp(when, startFrame, stopFrame)
                                            end --  or doStop
                                            if (not thisKeyedFrames[when]) then
                                                thisKeyedFrames[when] = true
                                                allKeyedFrames[when] = true
                                                iCount = iCount + 1
                                            end

                                            _keyIntrp = subChannel:GetKeyInterpMode(when)
                                            if (_keyIntrp == MOHO.INTERP_CYCLE) then
                                                subChannel:GetKeyInterp(when, interp)
                                                local cycleStartRel = interp.val1
                                                local cycleStartAbs = interp.val2
                                                local cycleStartWhen, isCycleAdditive, cycleStopWhen
                                                if (cycleStartAbs > -1) then
                                                    cycleStartWhen = cycleStartAbs
                                                    isCycleAdditive = (cycleStartRel == -1000000)
                                                else
                                                    cycleStartWhen = when - cycleStartRel
                                                    isCycleAdditive = (cycleStartAbs == -1000000)
                                                end

                                                cycleStopWhen = ((iKey + 1) < keyCount) and
                                                    (subChannel:GetKeyWhen(iKey + 1)) or
                                                    (stopFrame + 1) -- doStop??
                                                -- print("Get KeyedFrames this cyc start: [", thisLayer:Name() .. ":" .. thisType, "] @", when, ", ", cycleStartWhen, " -> ", cycleStopWhen)
                                                -- print(("  Get KeyedFrames this cyc start: [%s: %s] @ when: %d --> %d"):format(thisLayer:Name(), chInfo.name:Buffer(), when, cycleStartWhen, cycleStopWhen))

                                                local hitList = {} -- collect Cycled KF's
                                                for iCycWhen = cycleStartWhen, when do
                                                    if (thisKeyedFrames[iCycWhen]) or (iCycWhen == when) then
                                                        table.insert(hitList, {
                                                            when = iCycWhen
                                                        })
                                                    end
                                                end

                                                local cycleOffsetDiff = 0
                                                if (isCycleAdditive) then
                                                    -- todo cycleOffsetDiff = hitList[-1].co.y - fcurve_x.evaluate(hitList[0].co.x -1)
                                                end
                                                local cycleRange = when - cycleStartWhen + 1
                                                local cycleCount = 0
                                                local cycledRange = cycleCount * cycleRange
                                                local cycledOffsetDiff = cycleOffsetDiff * (cycleCount + 1)

                                                while ((when + cycledRange) < cycleStopWhen) do
                                                    local newKeyframeOffset = when + 1 + cycledRange - cycleStartWhen
                                                    -- print("  cycleCount: ", cycleCount)
                                                    for _, kf in ipairs(hitList) do
                                                        local newKeyframeWhen = newKeyframeOffset + kf.when
                                                        thisKeyedFrames[newKeyframeWhen] = true
                                                        allKeyedFrames[newKeyframeWhen] = true
                                                    end
                                                    cycleCount = cycleCount + 1
                                                    cycledRange = cycleCount * cycleRange
                                                    cycledOffsetDiff = cycleOffsetDiff * (cycleCount + 1)
                                                end
                                            end
                                            -- print(("%s when: #%d:%d (%s) %s --> @ %d :: "):format(thisLayer:Name(), i, j, chInfo.channelID, chInfo.name:Buffer(), when))
                                            -- print(("  [#%d] @ %d"):format(iKey, when))
                                        end
                                    end
                                end
                            end
                        end
                    end
                else
                    iCount = stopFrame - startFrame -- do FBF
                end

                if (isSwitch) then
                    -- dprint("isSwitch Get KeyedFrames: ", thisLayer:Name())
                    iCount = iCount + 1
                    thisKeyedFrames[startFrame] = true
                    allKeyedFrames[startFrame] = true
                end
            end

            if (iCount > 0) then
                if (keyedFrames[takeName] and keyedFrames[takeName][thisLayer:UUID()]) then
                    if (not self.doFBF) then -- no need to merge if do FBF
                        TableCopyDict(keyedFrames[takeName][thisLayer:UUID()], thisKeyedFrames)
                    end
                else
                    keyedFrames[takeName] = keyedFrames[takeName] or {}
                    keyedFrames[takeName][thisLayer:UUID()] = thisKeyedFrames
                end
                if params.skip_full then
                    keyedFrames[takeName][thisLayer:UUID()][startFrame] = true -- for bool/step
                end
            end
        end


        -- = Process Transforms

        local function ProcessLayerTranslation(thisLayer, params)
            local pose = params.pose or {
                x = 0,
                y = 0,
                w = 0,
                h = 0,
                llx = 0,
                lly = 0,
                llz = 0,
                invX = 0,
                invY = 0,
                invZ = 0
            }
            local takeName = params.takeName
            local animationTake = animTakesData[takeName]
            local animationData = {}
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}

            local animChan = thisLayer.fTranslation
            local min, max = {}, {}
            -- dprintf("preLT: [%s] [%s] ib:%s", thisLayer:Name(), takeName, params.is_bound)
            -- print("layerKeyedFrame:", dump(layerKeyedFrames))

            -- dprint("layerKeyedFrameSort:", dump(layerKeyedFramesSorted))
            -- dprint("layerTranslate:[", takeName, "] - ", dump(layerTranslate[takeName] and layerTranslate[takeName][thisLayer:UUID()] or {}))
            local animWhens = layerKeyedFramesSorted[takeName] and layerKeyedFramesSorted[takeName][thisLayer:UUID()] or
                {}
            local thisParams = {
                pose = pose,
                chanValues = layerTranslate[takeName],
                chanName = "layerTranslate:" .. takeName,
                whens = animWhens,
                is_bound = params.is_bound,
                takeName = takeName
            }
            -- dprint("#layerKeyedFramesSorted[takeName][thisLayer:UUID()]: ", #layerKeyedFramesSorted[takeName][thisLayer:UUID()])
            local keys = GetAnimValuesAtKeys(moho, thisLayer, animChan, callbackLayerTransXYZ, thisParams)
            -- dprintf("pstLT: [%s/%s] #%d", takeName, thisLayer:Name(), #keys)
            for _, key in ipairs(keys) do
                table.insert(animationData.when, key.time)
                table.insert(animationData.vals, key.val)
                table.insert(animationData.valsA, { key.val.x, key.val.y, key.val.z })
                if (_ == 1) then
                    min.t, max.t = key.time, key.time
                    min.x, max.x = key.val.x, key.val.x
                    min.y, max.y = key.val.y, key.val.y
                    min.z, max.z = key.val.z, key.val.z
                else
                    min.t = math.min(min.t, key.time)
                    max.t = math.max(max.t, key.time)
                    min.x = math.min(min.x, key.val.x)
                    max.x = math.max(max.x, key.val.x)
                    min.y = math.min(min.y, key.val.y)
                    max.y = math.max(max.y, key.val.y)
                    min.z = math.min(min.z, key.val.z)
                    max.z = math.max(max.z, key.val.z)
                end
                -- print(("    key.val: #%s, %s %s %s"):format(key.time, animationData.vals[_].x, key.val.y, key.val.z))
            end

            if (#animationData.when > 0) then
                animationData.vWidth = #animationData.valsA[1] -- XYZ
                -- dprint("[T] animationData.vWidth: ", takeName, #animationData.valsA, " >> ", animationData.vWidth, " -- ", #accessorsNode + 1)
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    [ndx("name")] = ("🕑T: %s (%s)"):format(params.layerName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount

                local accessorAnimTransNode = {
                    [ndx("name")] = "ΔT: " .. params.layerName,
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_VEC3
                    -- min = { min.x, min.y, min.z },
                    -- max = { max.x, max.y, max.z }

                }
                -- print("maxY:: ", accessorAnimTransNode.max[2])
                table.insert(accessorsNode, accessorAnimTransNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #animationTake.samplers, -- next
                    target = {
                        node = params.layerNodeRef and params.layerNodeRef or #nodesNode - 1,
                        path = "translation"
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 " .. params.layerName
                end

                local animationSampNode = {
                    -- [ndx("name")] = "T " .. params.layerName,
                    input = animationData.accessor - 1,                 -- timing
                    interpolation = "LINEAR",
                    output = animationData.accessor                     -- data
                }
                table.insert(animationTake.channels, animationChanNode) -- Node0 mainline
                table.insert(animationTake.samplers, animationSampNode)
            end
        end

        local function ProcessLayerRotation(thisLayer, params)
            local takeName = params.takeName
            local animationData = {}
            local animationTake = animTakesData[takeName]
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}

            local min, max = {}, {}
            local deg180 = math.pi / 2 -- temp 90° - should be 180 , but issues with 180° exactly
            local animChan = thisLayer.fRotationZ
            local animWhens = layerKeyedFramesSorted[takeName] and layerKeyedFramesSorted[takeName][thisLayer:UUID()] or
                {}
            -- dprint_("layer Rotate:[", takeName, params.layerName, "] - ", dump(layerRotate[takeName] and layerRotate[takeName][thisLayer:UUID()] or {}))

            local thisParams = {
                chanValues = layerRotate[takeName],
                chanName = "layerRotate:" .. takeName,
                whens = animWhens,
                takeName = takeName,
                layerName = params.layerName,
                splitDims = true,
                rotZ = params.rotZ or 0,
                is_bound = params.is_bound or false,
                is_skinned = params.is_skinned or false
            }
            local keys = GetAnimValuesAtKeys(moho, thisLayer, animChan, callbackLayerRotation, thisParams)
            -- dprintf("pstR: [%s/%s] #%d -- %s", takeName, params.layerName, #keys, dump(keys))
            local function angDiff(a, b)
                -- print(("angDiff: %s > %s"):format(a, b))
                a = a or 0
                b = b or 0
                return math.abs(a - b)
            end

            -- Extend Euler Series (if needed) -- can't exceed 180° differnce between keys
            local i = #keys
            while (i > 1) do
                -- dprint_(("QRZ %d: %.4f > %.4f (%.4f)"):format(i, math.deg(keys[i].val.z), keys[i - 1].val.z, keys[i].val.z - keys[i - 1].val.z))
                local function QuatSplitsXYZ()
                    local prev, next = keys[i - 1], keys[i]
                    local time1, r1 = prev.time, prev.val
                    local time2, r2 = next.time, next.val
                    local diffX, diffY, diffZ = angDiff(r1.x, r2.x), angDiff(r1.y, r2.y), angDiff(r1.z, r2.z)
                    local maxDiff = math.max(diffX, diffY, diffZ)
                    local isBigDiff = maxDiff > deg180

                    if isBigDiff then
                        -- print(("over: %s > %s (%s). Inject: %s"):format(r1, r2, r, n))
                        local segs = math.max(diffX, diffY, diffZ) / deg180
                        local numSegs = math.ceil(ssRound(segs, 3))
                        -- print((" ->> Diff: %.3f, Segs: %d ... %s"):format(math.deg(maxDiff), numSegs, segs))
                        local timeOff = (time1 + time2) / segs
                        for j = 1, numSegs - 1 do
                            table.insert(keys, i + (j - 1), {
                                time = timeOff * j,
                                val = EulerInterp(r1, r2, (j / segs))
                            })
                        end
                        -- QuatSplitsXYZ()
                    end
                end

                QuatSplitsXYZ()
                i = i - 1
            end
            -- print("#keys: ", #keys)
            -- print("--")
            -- print(table.unpack(keys))
            local qkey = {}
            for _, key in ipairs(keys) do
                table.insert(animationData.when, key.time)
                qkey.val, qkey.valA = GetQuaternion(key.val.x, key.val.y, key.val.z) -- !! overwrite key.val
                table.insert(animationData.vals, qkey.val)                           -- dict
                table.insert(animationData.valsA, qkey.valA)                         -- array
                if (_ == 1) then
                    min.t, max.t = key.time, key.time
                    min.x, max.x = qkey.val.x, qkey.val.x
                    min.y, max.y = qkey.val.y, qkey.val.y
                    min.z, max.z = qkey.val.z, qkey.val.z
                    min.w, max.w = qkey.val.w, qkey.val.w
                else
                    min.t = math.min(min.t, key.time)
                    max.t = math.max(max.t, key.time)
                    min.x = math.min(min.x, qkey.val.x)
                    max.x = math.max(max.x, qkey.val.x)
                    min.y = math.min(min.y, qkey.val.y)
                    max.y = math.max(max.y, qkey.val.y)
                    min.z = math.min(min.z, qkey.val.z)
                    max.z = math.max(max.z, qkey.val.z)
                    min.w = math.min(min.w, qkey.val.w)
                    max.w = math.max(max.w, qkey.val.w)
                end
                -- print(("    R key.val: #%.3fs (#%.0f), %.4f %.4f %.4f %.4f"):format(key.time, frm, qkey.val.x, qkey.val.y, qkey.val.z, qkey.val.w))
                -- print(("%.1fs: @%03.1f° (%.3f) - \t%.3f\t%.3f\t%.3f\t%.3f"):format(key.time, math.deg(r), r,
                -- table.unpack(key.valA)))
            end

            if (#animationData.when > 0) then
                animationData.vWidth = #animationData.valsA[1] -- XYZW
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    [ndx("name")] = ("🕑R: %s (%s)"):format(params.layerName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount

                local accessorAnimNode = {
                    [ndx("name")] = "ΔR: " .. params.layerName,
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_VEC4
                }
                table.insert(accessorsNode, accessorAnimNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #animationTake.samplers, -- next
                    target = {
                        node = params.layerNodeRef and params.layerNodeRef or #nodesNode - 1,
                        path = "rotation"
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 " .. params.layerName
                end

                local animationSampNode = {
                    input = animationData.accessor - 1,                 -- timing
                    interpolation = "LINEAR",
                    output = animationData.accessor                     -- data
                }
                table.insert(animationTake.channels, animationChanNode) -- Node0 mainline
                table.insert(animationTake.samplers, animationSampNode)
            end
        end

        local function ProcessLayerScale(thisLayer, params)
            -- dprint("Process LayerScale: ", thisLayer:Name())
            -- +visible
            local takeName = params.takeName
            local animationData = {}
            local animationTake = animTakesData[takeName]
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}
            local min, max = {}, {}

            local animWhens = layerKeyedFramesSorted[takeName] and layerKeyedFramesSorted[takeName][thisLayer:UUID()] or
                {}
            local animChan = thisLayer.fScale

            -- dprint("layerScale:[", takeName, "] - ", dump(layerScale[takeName] and layerScale[takeName][thisLayer:UUID()] or {}))
            local thisParams = {
                chanValues = layerScale[takeName],
                chanName = "layerScale:" .. takeName,
                whens = animWhens,
                takeName = takeName
            }
            local keys = GetAnimValuesAtKeys(moho, thisLayer, animChan, callbackLayerScale, thisParams)
            -- if #keys > 0 then dprint(thisParams.chanName, dump(keys)) end

            for _, key in ipairs(keys) do
                table.insert(animationData.when, key.time)
                local _val = key.val
                table.insert(animationData.vals, _val)                        -- dict
                table.insert(animationData.valsA, { _val.x, _val.y, _val.z }) -- array
                -- dprint(("    key.val: #%s, %.3f,%.3f,%.3f"):format(key.time, _val.x, _val.y, _val.z))
                if (_ == 1) then
                    min.t, max.t = key.time, key.time
                    min.x, max.x = _val.x, _val.x
                    min.y, max.y = _val.y, _val.y
                    min.z, max.z = _val.z, _val.z
                else
                    min.t = math.min(min.t, key.time)
                    max.t = math.max(max.t, key.time)
                    min.x = math.min(min.x, _val.x)
                    max.x = math.max(max.x, _val.x)
                    min.y = math.min(min.y, _val.y)
                    max.y = math.max(max.y, _val.y)
                    min.z = math.min(min.z, _val.z)
                    max.z = math.max(max.z, _val.z)
                end
            end

            -- dprint("Process LayerScale: ", thisLayer:Name(), " - preWhens")
            if (#animationData.when > 0) then
                animationData.vWidth = #animationData.valsA[1] -- XYZ
                -- dprint("[S] animationData.vWidth: ", animationData.vWidth, " -- ", #accessorsNode + 1)
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    -- [ndx("name")] = "🕑S: " .. params.layerName,
                    [ndx("name")] = ("🕑S: %s (%s)"):format(params.layerName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount

                local accessorAnimNode = {
                    [ndx("name")] = "ΔS: " .. params.layerName,
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_VEC3
                }
                table.insert(accessorsNode, accessorAnimNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #animationTake.samplers, -- next
                    target = {
                        -- [ndx("info")] = "🔍 " .. params.layerName,
                        node = params.layerNodeRef and params.layerNodeRef or #nodesNode - 1,
                        path = "scale"
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 " .. params.layerName
                end

                local animationSampNode = {
                    input = animationData.accessor - 1,                 -- timing                           --timing
                    interpolation = "LINEAR",
                    output = animationData.accessor                     -- data                         -- data
                }
                table.insert(animationTake.channels, animationChanNode) -- Node0 mainline
                table.insert(animationTake.samplers, animationSampNode)
            end
            -- dprint("Process LayerScale: ", thisLayer:Name(), " - Done")
        end

        local function ProcessLayerVisible(thisLayer, takeName, params)
            -- dprintf("--Process LayerVisible: %s (%s)", thisLayer:Name(), takeName)
            local animationData = {}
            local animationTake = animTakesData[takeName]
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}
            local min, max = {}, {}
            local thisLayerUUID = thisLayer:UUID()
            local animChan = thisLayer.fVisibility

            -- #0716 - try Dynam vis frames sorted
            local animWhens = {}
            if (layerVisible[takeName] and layerVisible[takeName][thisLayerUUID]) then
                -- Convert dict to sorted array
                for when, _ in pairs(layerVisible[takeName][thisLayerUUID]) do
                    table.insert(animWhens, when)
                end
                table.sort(animWhens)
            end
            -- dprintf_("      process LayerVis: %s (%s) -- whens #%d [%s ⟪ %s]", thisLayer:Name(), takeName, #animWhens, dump(animWhens), dump(layerVisible[takeName][thisLayerUUID]))

            -- local animWhens = layerVisibleFramesSorted[takeName] and layerVisibleFramesSorted[takeName][thisLayerUUID] or {}
            local thisParams = {
                chanValues = layerVisible[takeName],
                chanName = "layerVisible:" .. takeName,
                whens = animWhens,
                is_switched = true,
                takeName = takeName
            }

            local keys = GetAnimValuesAtKeys(moho, thisLayer, animChan, callbackLayerVisibility, thisParams) -- 0 or 1
            -- dprintf("  process LayerVisible: %s (%s) -- whens#: %s, keys: %s", thisLayer:Name(), takeName, #animWhens, dump(keys))
            for _, key in ipairs(keys) do
                table.insert(animationData.when, key.time)
                local _val = {
                    x = 1,
                    y = 1,
                    z = 1
                }
                local _vis = key.val
                _val.x, _val.y, _val.z = _val.x * _vis, _val.y * _vis, _val.z * _vis -- bit shite
                table.insert(animationData.vals, _val)                               -- dict
                table.insert(animationData.valsA, { _val.x, _val.y, _val.z })        -- array
                -- dprint(("    key.val: #%s, %.3f,%.3f,%.3f"):format(key.time, _val.x, _val.y, _val.z))
                if (_ == 1) then
                    min.t, max.t = key.time, key.time
                    min.x, max.x = _val.x, _val.x
                    min.y, max.y = _val.y, _val.y
                    min.z, max.z = _val.z, _val.z
                else
                    min.t = math.min(min.t, key.time)
                    max.t = math.max(max.t, key.time)
                    min.x = math.min(min.x, _val.x)
                    max.x = math.max(max.x, _val.x)
                    min.y = math.min(min.y, _val.y)
                    max.y = math.max(max.y, _val.y)
                    min.z = math.min(min.z, _val.z)
                    max.z = math.max(max.z, _val.z)
                end
            end

            if (#animationData.when > 0) then
                -- dprint("  ** GotData Process LayerVis: ", thisLayer:Name())
                local ghostNode = ghostNodeMap["VIS|" .. thisLayerUUID]
                if (not ghostNode) then
                    ghostNode = {}
                    table.insert(ghostsNode, ghostNode)
                    ghostNode.name = ("👻 %s|%s"):format("V", params.layerName:sub(3))
                    ghostNode.childID = params.layerNodeRef and params.layerNodeRef or #nodesNode - 1
                    ghostNode.parentChilds = params.parentChilds
                    ghostNode.parentChildsID = params.parentChildsID
                    -- dprintf_(" params.layerNodeRef: lnr: %s --- chID: %s -- pchID: %s", params.layerNodeRef, ghostNode.childID, ghostNode.parentChildsID)
                    ghostNodeMap["VIS|" .. thisLayerUUID] = ghostNode
                    ghostNode.animChanNodes = {}
                end

                animationData.vWidth = #animationData.valsA[1] -- XYZ
                -- dprint("[S] animationData.vWidth: ", animationData.vWidth, " -- ", #accessorsNode + 1)
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    [ndx("name")] = ("🕑V: %s (%s)"):format(params.layerName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount

                local accessorAnimNode = {
                    [ndx("name")] = "ΔV: " .. params.layerName,
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_VEC3
                }
                table.insert(accessorsNode, accessorAnimNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #animationTake.samplers,
                    target = {
                        node = -1,
                        path = "scale"
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 (V)" .. params.layerName
                end
                table.insert(ghostNode.animChanNodes, animationChanNode)

                local animationSampNode = {
                    input = animationData.accessor - 1, -- timing
                    interpolation = "STEP",
                    output = animationData.accessor     -- data
                }
                table.insert(animationTake.channels, animationChanNode)
                table.insert(animationTake.samplers, animationSampNode)
            end
        end

        local function ProcessBoneTranslation(thisBone, takeName, params)
            local nodeRef = params.nodeRef
            local animationTake = animTakesData[takeName]
            local animationData = {}
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}

            local animChan = thisBone.fAnimPos
            params.chanValues = boneTranslate[takeName]
            params.chanName = "boneTranslate:" .. takeName
            local min, max = {}, {}
            -- dprint("preBT: [", takeName, "]", params.boneNode.name, " #", #params.whens, params.oriX)
            -- dprint("pstBT: ", #keys)

            local keys = GetAnimValuesAtKeys(moho, params.layer, animChan, callbackBoneTransXY, params)
            for _, key in ipairs(keys) do
                table.insert(animationData.when, key.time)
                table.insert(animationData.vals, key.val)
                table.insert(animationData.valsA, { key.val.x, key.val.y, key.val.z })
                if (_ == 1) then
                    min.t, max.t = key.time, key.time
                    min.x, max.x = key.val.x, key.val.x
                    min.y, max.y = key.val.y, key.val.y
                    min.z, max.z = key.val.z, key.val.z
                else
                    min.t = math.min(min.t, key.time)
                    max.t = math.max(max.t, key.time)
                    min.x = math.min(min.x, key.val.x)
                    max.x = math.max(max.x, key.val.x)
                    min.y = math.min(min.y, key.val.y)
                    max.y = math.max(max.y, key.val.y)
                    min.z = math.min(min.z, key.val.z)
                    max.z = math.max(max.z, key.val.z)
                end
                -- print(("BT  [%s]  key.val: #%s, %s %s %s"):format(thisBone:Name(), key.time, animationData.vals[_].x, key.val.y,
                --     key.val.z))
            end

            -- print("maxY:: ", max.y)
            if (#animationData.when > 0) then
                animationData.vWidth = #animationData.valsA[1] -- XYZ
                -- print("[T] animationData.vWidth: ", animationData.vWidth, " -- ", #accessorsNode + 1)
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    [ndx("name")] = ("🦴🕑T: %s (%s)"):format(params.boneNode.thisName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount

                local accessorAnimTransNode = {
                    [ndx("name")] = ("🦴ΔT: %s (%s)"):format(params.boneNode.thisName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_VEC3
                }

                table.insert(accessorsNode, accessorAnimTransNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #animationTake.samplers, -- next
                    target = {
                        -- [ndx("info")] = "🔍 " .. params.boneNode.thisName .. "__" .. params.layerName,
                        node = nodeRef, -- #nodesNode - 1 + ...,
                        path = "translation"
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 " .. params.boneNode.thisName .. "__" ..
                        params.layerName
                end

                local animationSampNode = {
                    input = animationData.accessor - 1,                 -- timing
                    interpolation = "LINEAR",
                    output = animationData.accessor                     -- data
                }
                table.insert(animationTake.channels, animationChanNode) -- Node0 mainline
                table.insert(animationTake.samplers, animationSampNode)
            end
        end

        -- Returns the Smart Bone Action details, with both the bone rotationDelta
        -- on each Action, to calculate the interporlation, and the Morph Targets that
        -- we should animate to simulate the Smart Bone.
        -- First return value is an array with
        local function GatherSmartBoneDetails(layer, thisBone)
            local deltas = {}
            local detectedSmartBones = {}
            for act = 0, thisBone.fAnimAngle:CountActions() - 1 do
                local actionName = thisBone.fAnimAngle:ActionName(act)
                local isThisBoneAction2 = string.find(actionName, thisBone:Name() .. " 2", 1, true) == 1
                local isThisBoneAction1 = not isThisBoneAction2 and
                    string.find(actionName, thisBone:Name(), 1, true) == 1
                if isThisBoneAction1 or isThisBoneAction2 then
                    -- Calculate the range of Smart Bone animation
                    layer:ActivateAction(actionName)
                    local lastFrame = thisBone.fAnimAngle:Duration()
                    local entryValue = thisBone.fAnimAngle:GetValue(0)
                    local lastValue = thisBone.fAnimAngle:GetValue(lastFrame)
                    layer:ActivateAction("")

                    local sbdIndex = isThisBoneAction1 and 1 or isThisBoneAction2 and 2
                    deltas[sbdIndex] = {
                        entryValue,
                        lastValue
                    }
                    -- Look for layers that have Morph Targets related to this Smart Bone
                    for layerUUID, actions in pairs(layerMorphTargets) do
                        if (actions[actionName]) then
                            -- As the morph targets are introduced in layerMorphTargets
                            -- in the same order they are read, we can rely on the index
                            local i = 0
                            for morph, _ in pairs(actions) do
                                if (morph == actionName) then
                                    local sbdIndex = isThisBoneAction1 and 1 or isThisBoneAction2 and 2
                                    detectedSmartBones[sbdIndex] = detectedSmartBones[sbdIndex] or {}
                                    table.insert(detectedSmartBones[sbdIndex], {
                                        layerUUID = layerUUID,
                                        index = i
                                    })
                                    break
                                end
                                i = i + 1
                            end
                        end
                    end
                end
            end
            return deltas, detectedSmartBones
        end

        local function ProcessBoneRotation(thisBone, takeName, params)
            local nodeRef = params.boneNode.nodeRef
            local animationTake = animTakesData[takeName]
            local animationData = {}
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}
            local min, max = {}, {}

            -- dprint("Rota thisBone: ", thisBone:Name(), takeName)
            local animChan = thisBone.fAnimAngle -- thisBone.f Angle --
            params.chanValues = boneRotate[takeName]
            params.chanName = "boneRotate:" .. takeName
            local smartBoneDeltas, detectedMorphTargets = GatherSmartBoneDetails(params.layer, thisBone)
            local keys = GetAnimValuesAtKeys(moho, params.layer, animChan, callbackBoneRotation, params)
            if detectedMorphTargets[1] or detectedMorphTargets[2] then
                extrasNode.smartBones[params.boneNode.thisName] = {}
            end
            -- Add the Smart Bone delta values to the extras for other Engine optional integrations
            -- At this point we're adding the layerUUID and index of the corresponding morph target.
            -- When processing the layer we substitute layerUUID by the node index of the mesh
            if detectedMorphTargets[1] then
                extrasNode.smartBones[params.boneNode.thisName]["smartBone1Range"] = smartBoneDeltas[1]
                extrasNode.smartBones[params.boneNode.thisName]["smartBone1Morph"] = extrasNode.smartBones[params.boneNode.thisName]["smartBone1Morph"] or {}
                table.insert(extrasNode.smartBones[params.boneNode.thisName]["smartBone1Morph"], detectedMorphTargets[1])
            end
            if detectedMorphTargets[2] then
                extrasNode.smartBones[params.boneNode.thisName]["smartBone2Range"] = smartBoneDeltas[2]
                extrasNode.smartBones[params.boneNode.thisName]["smartBone2Morph"] = extrasNode.smartBones[params.boneNode.thisName]["smartBone2Morph"] or {}
                table.insert(extrasNode.smartBones[params.boneNode.thisName]["smartBone2Morph"], detectedMorphTargets[2])
            end

            local i = #keys
            while (i > 1) do
                local qtrPi = 1.5707963267949 -- TODO #SC540913 90° or 180°
                -- print(("%d: %.4f > %.4f (%.4f)"):format(i, math.deg(keys[i].val), keys[i - 1].val, keys[i].val - keys[i - 1].val))
                local function QuatSplits()
                    local t1, t2 = keys[i - 1].time, keys[i].time
                    local r1, r2 = keys[i - 1].val, keys[i].val
                    if math.abs(r2 - r1) > qtrPi then
                        table.insert(keys, i, {
                            time = ((t2 - t1) / 2 + t1),
                            val = ((r2 - r1) / 2 + r1)
                        })
                        i = i + 1
                        QuatSplits()
                    end
                end
                QuatSplits()
                i = i - 1
            end

            -- print("--")
            -- print(table.unpack(keys))
            for _, key in ipairs(keys) do
                table.insert(animationData.when, key.time)
                ---@diagnostic disable-next-line: assign-type-mismatch
                -- dprint(("    R pre.val: [%s] #%s, %s (%.2f)"):format(params.boneNode.thisName, key.time, key.val, math.deg(r)))
                local angle = key.val
                key.val, key.valA = GetQuaternion(0, 0, key.val) -- !! overwrite key.val x, y, Z
                table.insert(animationData.vals, key.val)        -- dict
                table.insert(animationData.valsA, key.valA)      -- array
                if (_ == 1) then
                    min.t, max.t = key.time, key.time
                    min.x, max.x = key.val.x, key.val.x
                    min.y, max.y = key.val.y, key.val.y
                    min.z, max.z = key.val.z, key.val.z
                    min.w, max.w = key.val.w, key.val.w
                else
                    min.t = math.min(min.t, key.time)
                    max.t = math.max(max.t, key.time)
                    min.x = math.min(min.x, key.val.x)
                    max.x = math.max(max.x, key.val.x)
                    min.y = math.min(min.y, key.val.y)
                    max.y = math.max(max.y, key.val.y)
                    min.z = math.min(min.z, key.val.z)
                    max.z = math.max(max.z, key.val.z)
                    min.w = math.min(min.w, key.val.w)
                    max.w = math.max(max.w, key.val.w)
                end

                -- Calculate morph target values if we have detected any so we can later bake them into the animation
                local function preProcessMorphAmount(rotationDelta, morphTarget)
                    local morphValue = (angle - rotationDelta[1]) /
                        (rotationDelta[2] - rotationDelta[1])
                    morphValue = math.max(0, math.min(1, morphValue)) -- Clamp 0-1
                    morphAnimationData[morphTarget.layerUUID] = morphAnimationData[morphTarget.layerUUID] or {}
                    morphAnimationData[morphTarget.layerUUID][morphTarget.index] = morphAnimationData
                        [morphTarget.layerUUID][morphTarget.index] or {}
                    morphAnimationData[morphTarget.layerUUID][morphTarget.index][takeName] = morphAnimationData
                        [morphTarget.layerUUID][morphTarget.index]
                        [takeName] or {}
                    table.insert(morphAnimationData[morphTarget.layerUUID][morphTarget.index][takeName],
                        { when = key.time, value = morphValue })
                end

                -- Preprocess the Morph amount for each layer at each time. These are then
                -- inserted as a Channel and Sampler, as well as the required buffer data
                -- and accessor during ProcessLayer
                if detectedMorphTargets[1] then
                    for _, detectedMorphTarget in ipairs(detectedMorphTargets[1]) do
                        preProcessMorphAmount(smartBoneDeltas[1], detectedMorphTarget)
                    end
                end

                if detectedMorphTargets[2] then
                    for _, detectedMorphTarget in ipairs(detectedMorphTargets[2]) do
                        preProcessMorphAmount(smartBoneDeltas[2], detectedMorphTarget)
                    end
                end
            end

            if (#animationData.when > 0) then
                animationData.vWidth = #animationData.valsA[1] -- XYZW
                -- print("[R] animationData.vWidth: ", animationData.vWidth, " -- ", #accessorsNode + 1)
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    [ndx("name")] = ("🦴🕑R: %s (%s)"):format(params.boneNode.thisName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount

                local accessorAnimNode = {
                    [ndx("name")] = ("🦴ΔR: %s (%s)"):format(params.boneNode.thisName, takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_VEC4

                }
                table.insert(accessorsNode, accessorAnimNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #animationTake.samplers, -- next
                    target = {
                        node = nodeRef,                -- #nodes Node - 1 + boneID,
                        path = "rotation"
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 " .. params.boneNode.thisName .. "__" ..
                        params.layerName
                end

                local animationSampNode = {
                    input = animationData.accessor - 1,                 -- timing
                    interpolation = "LINEAR",
                    output = animationData.accessor                     -- data
                }
                table.insert(animationTake.channels, animationChanNode) -- Node0 mainline
                table.insert(animationTake.samplers, animationSampNode)

                -- Morph Targets Animation is taken care of in ProcessLayer
            end
        end

        local function ProcessMorphTargets(thisLayerUUID, actionName, params)
            local actionData = animTakesData[actionName]
            if (not morphAnimationData[thisLayerUUID]) then
                return
            end

            local function FilterDuplicates(arr)
                local seen = {}
                local result = {}

                for _, value in ipairs(arr) do
                    if not seen[value] then
                        seen[value] = true
                        table.insert(result, value)
                    end
                end

                return result
            end

            local function GetMorphFrames(actionName, data)
                local frames = {}
                for _, actions in pairs(data) do
                    for _, entry in ipairs(actions[actionName] or {}) do
                        table.insert(frames, entry.when)
                    end
                end
                table.sort(frames)
                frames = FilterDuplicates(frames)
                return frames
            end

            local morphFrames = GetMorphFrames(actionName, morphAnimationData[thisLayerUUID])

            local function GetInterpolatedValue(when, actionName, data, index)
                if data[index] and data[index][actionName] then
                    local foundLowerBound = false
                    local i = 1
                    local key = data[index][actionName][i]
                    local previousKey = key
                    local nextKey
                    while not foundLowerBound and key do
                        if key.when > when then
                            foundLowerBound = true
                            nextKey = key
                            break
                        end
                        previousKey = key
                        i = i + 1
                        key = data[index][actionName][i]
                    end
                    if not foundLowerBound then
                        -- if we don't have a lower bound, return the last key as that represents the max
                        return previousKey.value
                    else
                        -- otherwise interpolate between both bounds
                        local t = (when - previousKey.when) / (nextKey.when - previousKey.when)
                        return previousKey.value * (1.0 - t) + nextKey.value * t
                    end
                else
                    return 0
                end
            end
            local animationData = {}
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}
            local morphCounts = 0
            local min, max = { t = 99999.0, v = 999999.0 }, { t = 0.0, v = -999999.0 }
            for _, t in ipairs(morphFrames) do
                table.insert(animationData.when, t)
                local values = {}
                local i = 0
                for _ in pairs(layerMorphTargets[thisLayerUUID]) do
                    local v = GetInterpolatedValue(t, actionName, morphAnimationData[thisLayerUUID], i)
                    table.insert(values, v)
                    min.v = math.min(min.v, v)
                    max.v = math.max(max.v, v)
                    i = i + 1
                end
                min.t = math.min(min.t, t)
                max.t = math.max(max.t, t)
                morphCounts = math.max(morphCounts, i)
                table.insert(animationData.vals, values)
                table.insert(animationData.valsA, values)
            end
            if (#animationData.when > 0) then
                animationData.vWidth = morphCounts
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    [ndx("name")] = ("Morph🕑: %s"):format(actionName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount

                local accessorAnimNode = {
                    [ndx("name")] = ("MorphΔ: %s"):format(actionName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount * morphCounts,
                    type = self.TYPE_SCALAR,
                    min = { min.v },
                    max = { max.v }
                }
                table.insert(accessorsNode, accessorAnimNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #actionData.samplers, -- next
                    target = {
                        node = params.nodeRef,
                        path = "weights"
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 " .. params.boneNode.thisName .. "__" ..
                        params.layerName
                end

                local animationSampNode = {
                    input = animationData.accessor - 1,              -- timing
                    interpolation = "LINEAR",
                    output = animationData.accessor                  -- data
                }
                table.insert(actionData.channels, animationChanNode)
                table.insert(actionData.samplers, animationSampNode)
            end
        end

        local function callbackBoneScaleVals(animData, key, min, max, _iter)
            table.insert(animData.valsA, { key.val.x, key.val.y, key.val.z }) -- x,y,z same
            if (_iter == 1) then
                min.t, max.t = key.time, key.time
                min.x, max.x = key.val.x, key.val.x
                min.y, max.y = min.x, max.x
                min.z, max.z = min.x, max.x -- or 0,0 ?
            else
                min.t = math.min(min.t, key.time)
                max.t = math.max(max.t, key.time)
                min.x = math.min(min.x, key.val.x)
                max.x = math.max(max.x, key.val.x)
                min.y, max.y = min.x, max.x
                min.z, max.z = min.x, max.x -- or 0,0 ?
            end
        end

        local function ProcessBoneTransform(thisBone, takeName, params)
            local nodeRef = params.nodeRef
            local animationTake = animTakesData[takeName]
            local animationData = {}
            animationData.when = {}
            animationData.vals = {}
            animationData.valsA = {}

            local animChan = params.animChan
            local min, max = {}, {}
            -- dprint_("preBT: [", takeName, "]", params.boneNode.name, " #", #params.whens)
            -- dprint("pstBT: ", #keys)
            local keys = GetAnimValuesAtKeys(moho, params.layer, animChan, params.callback, params)
            for i, key in ipairs(keys) do
                table.insert(animationData.when, key.time)
                table.insert(animationData.vals, key.val)
                params.callbackVals(animationData, key, min, max, i)
                -- max.z = math.max(max.z or key.val.z, key.val.z)
                -- dprint_(("BT  [%s]  key.val: #%s, %s %s"):format(thisBone:Name(), key.time, animationData.vals[i].x, key.val.y)) --     key.val.z))
            end

            local prefix = params.prefix or ""
            if (#animationData.when > 0) then
                animationData.vWidth = #animationData.valsA[1] -- XYZ
                -- print("[T] animationData.vWidth: ", animationData.vWidth, " -- ", #accessorsNode + 1)
                animationData.accessor = #accessorsNode + 1
                table.insert(animationsData, animationData)

                local dCount = #animationData.when
                local accessorAnimTimeNode = {
                    [ndx("name")] = ("🦴🕑%s: %s (%s)"):format(params.legend, prefix .. params.boneNode.thisName,
                        takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = self.TYPE_SCALAR,
                    min = { min.t },
                    max = { max.t }

                }
                table.insert(accessorsNode, accessorAnimTimeNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount
                local accessorAnimTransNode = {
                    [ndx("name")] = ("🦴Δ%s: %s (%s)"):format(params.legend, prefix .. params.boneNode.thisName,
                        takeName),
                    bufferView = -1,
                    byteOffset = animByteOffset,
                    componentType = self.FLOAT,
                    count = dCount,
                    type = params.dataType
                }
                table.insert(accessorsNode, accessorAnimTransNode)
                animByteOffset = animByteOffset + self.FLOAT_WIDTH * dCount * animationData.vWidth

                local animationChanNode = {
                    sampler = #animationTake.samplers, -- next
                    target = {
                        node = nodeRef,                -- #nodesNode - 1 + ...,
                        path = params.targetPath
                    }
                }
                if doNotes then
                    animationChanNode.target[ndx("info")] = "🔍 " .. params.boneNode.thisName .. "__" ..
                        params.layerName
                end

                local animationSampNode = {
                    input = animationData.accessor - 1,                 -- timing
                    interpolation = params.interpMode or "LINEAR",
                    output = animationData.accessor                     -- data
                }
                table.insert(animationTake.channels, animationChanNode) -- Node0 mainline
                table.insert(animationTake.samplers, animationSampNode)
            end
        end

        local function ProcessBoneScale(thisBone, takeName, params)
            params.animChan = thisBone.fAnimScale -- Interp only
            params.chanValues = boneScale[takeName]
            params.chanName = "boneScale:" .. takeName
            params.legend = "S"
            params.targetPath = "scale"
            params.dataType = self.TYPE_VEC3
            params.callback = callbackBoneScale
            params.callbackVals = callbackBoneScaleVals
            ProcessBoneTransform(thisBone, takeName, params) -- norm
        end

        -- Bone End Flip >> -ve Y Scale
        local function ProcessBoneEndFlip(thisBone, takeName, params) -- Flip H
            params.animChan = thisBone.fFlipH                         -- Interp only
            params.chanValues = boneEndFlip[takeName]
            params.chanName = "boneEndFlip:" .. takeName
            params.legend = "EF"
            params.targetPath = "scale"
            params.interpMode = "STEP"
            params.dataType = self.TYPE_VEC3
            params.callback = callbackBoneEndFlip
            params.callbackVals = callbackBoneScaleVals
            params.nodeRef = params.boneNode.nodeRef
            ProcessBoneTransform(thisBone, takeName, params)
        end

        -- Bone Side Flip >> -ve X Scale
        local function ProcessBoneSideFlip(thisBone, takeName, params) -- Flip V
            params.animChan = thisBone.fFlipV                          -- Interp only
            params.chanValues = boneSideFlip[takeName]
            params.chanName = "boneSideFlip:" .. takeName
            params.legend = "SF"
            params.targetPath = "scale"
            params.interpMode = "STEP"
            params.dataType = self.TYPE_VEC3
            params.callback = callbackBoneSideFlip
            params.callbackVals = callbackBoneScaleVals
            params.nodeRef = params.boneNode.nodeRef
            ProcessBoneTransform(thisBone, takeName, params)
        end

        ----------------------------------------
        -- = Process Layers
        ----------------------------------------

        local function PrepSortedFrames(keyedFrames, keyedFramesSorted, takeName, uuid, isMainline)
            if (keyedFrames[takeName] and keyedFrames[takeName][uuid]) then
                keyedFramesSorted[takeName] = {}
                keyedFramesSorted[takeName][uuid] = {}
                keyedFrames[takeName][uuid][startFrame] = true
                if (isMainline or doStop) then
                    keyedFrames[takeName][uuid][stopFrame] = true
                end

                for when, _ in pairs(keyedFrames[takeName][uuid]) do
                    table.insert(keyedFramesSorted[takeName][uuid], when)
                end

                table.sort(keyedFramesSorted[takeName][uuid])
                -- dprint("  LayerKFSortedLdump @ ", table.unpack(keyedFramesSorted[takeName][uuid] or {}))
            end
        end -- PrepSortedFrames---

        local function PreProcessLayer(thisLayer, params)
            local thisLayerUUID = thisLayer:UUID()
            -- Render the Image Texture
            if not layerImages[thisLayerUUID] then
                RenderImage(moho, thisLayer)
            end

            -- per layer options
            local noBones = HasUserTag(thisLayer, "gltf_nobones", params.no_bones or self.noBones) -- Simulate Release all (no bones influence)
            local noMesh = HasUserTag(thisLayer, "gltf_nomesh", params.no_mesh or self.noMesh)     -- Disable 'custom' mesh for this layer
            local noWarp = HasUserTag(thisLayer, "gltf_nowarp", params.no_warp or self.noWarp)     -- Disable Warp layers for this layer
            local noMeshBones = false

            local skel, boneCount, layerIsRigged, parentBindID
            local groupBind = params.group_bind

            -- If Parent is bound and (not a functional bone group) then inherit bindings
            if groupBind and params.parent_type ~= self.PARENTTYPE_BONES then
                skel = groupBind.skel
                boneCount = groupBind.count
                layerIsRigged = true
                parentBindID = groupBind.id
            else
                skel = thisLayer:ControllingSkeleton()
                boneCount = skel and skel:CountBones() or 0
                layerIsRigged = boneCount > 0 -- todo more checks
                parentBindID = layerIsRigged and ti(thisLayer:LayerParentBone()) or
                    -1                        -- Could be set prev, even if not current in bone group
                parentBindID = parentBindID < boneCount and parentBindID or
                    -1                        -- potential issue with changed rig
            end

            local layerIsWarped = false                                   -- Warp/Quad
            local layerNotMasked = thisLayer:LayerType() ~= MOHO.LT_GROUP -- Only Maksed Groups can be in ProcessLayer
            -- local layerNotMesh  = thisLayer:LayerType() ~= MOHO.LT_VECTOR and layerNotMasked
            -- local layer Unbound  = parentBindID == -1 --layerNotMesh and p
            local warpMesh

            -- todo: needs review
            local function GetSubWarpLayer(layer)
                layer = moho:LayerAsGroup(layer)
                for i = layer:CountLayers() - 1, 0, -1 do
                    local subLayer = layer:Layer(i)
                    if (subLayer:IsVisible()) then
                        if subLayer:IsGroupType() then -- todo: exclude bone groups
                            -- GetSubWarpLayer(subLayer, _thisLayerUUID) -- reuse same UUID
                        else
                            -- -- todo if not warplayer
                            local _warpLayer = subLayer:GetWarpLayer()
                            if _warpLayer then
                                return _warpLayer
                            end
                        end
                    end
                end
            end

            local warpIsRigged, warpLayer
            if (not params.is_masked) then
                warpLayer = thisLayer:GetWarpLayer()
            else
                -- Get what warp layer is influencing the sublayers
                warpLayer = GetSubWarpLayer(thisLayer) -- uses first found
            end
            warpLayer = (not noWarp) and warpLayer and moho:LayerAsVector(warpLayer)
            -- TODO: noMesh is always set to true for some reason. Review it
            -- if (warpLayer and not noMesh) then -- todo: Needs triangulation check .. > 3 points? ... and warpLayer:ContinuousTriangulation() see Kukalan not contnuous
            if (warpLayer) then -- todo: Needs triangulation check .. > 3 points? ... and warpLayer:ContinuousTriangulation() see Kukalan not contnuous
                dprint("  ** has WarpLayer: ", warpLayer and warpLayer:Name())
                layerIsWarped = true
                warpMesh = warpLayer:Mesh()
                local warpSkel = warpLayer:ControllingSkeleton()
                warpIsRigged = (warpSkel and warpSkel:CountBones() or 0) > 0
            end

            local meshLayer = moho:LayerAsVector(thisLayer)
            local mesh = layerIsWarped and warpMesh or (meshLayer and meshLayer:Mesh())
            local meshBound = mesh and (not mesh:AllPointsUnbound())
            local layerUnbound = layerNotMasked and (parentBindID == -1) and not meshBound

            -- Populates layerBoneInfluence, didBoneInfluence and layerPointInfluence for _thisLayerUUID
            -- Defines if a certain layers (Normal or Mesh) is influenced by which bones. Calculates influence of bones
            -- down to the mesh point if either bound, or flexi-bound to the bone.
            -- todo: we can probably refactor this to separate from Warp and no Warp
            local function GetBoneInfluence(_thisLayer, _thisLayerUUID, _parentBindID)
                -- dprint("  ** Get BoneInfluence: ", _thisLayer:Name())
                didBoneInfluence[_thisLayerUUID] = {}
                layerBoneInfluence[_thisLayerUUID] = {}
                layerPointInfluence[_thisLayerUUID] = {}
                -- local _thisLayerName = _thisLayer:Name()
                local isLinked = false
                -- dprint("PL layerIsRigged: ", _thisLayer:Name(), "isRig: ", ts(layerIsRigged), " @ pBID: ", _parentBindID, " - Linked: ", ts(_thisLayer:IsIncludedInFlexiBoneSubset(0)))
                if (_parentBindID > -1) then -- Layer Binding (Single Bone)
                    table.insert(layerBoneInfluence[_thisLayerUUID], _parentBindID)
                    didBoneInfluence[_thisLayerUUID][_parentBindID] = true
                    -- dprint(" pre influence: Layer Binding: ", _parentBindID, " -> ", skel:Bone(_parentBindID):Name())
                else
                    -- Linked Bones?
                    for iBone = 0, boneCount - 1 do
                        if _thisLayer:IsIncludedInFlexiBoneSubset(iBone) then
                            -- dprint(" pre pre influence: Flexi Binding: [", iBone, "] -> ", skel:Bone(iBone):Name())
                            if (skel:Bone(iBone).fStrength > 0) then -- todo perf (pre Bones)
                                table.insert(layerBoneInfluence[_thisLayerUUID], iBone)
                                -- dprint(" pre influence: Flexi Binding: [", iBone, "] -> ", skel:Bone(iBone):Name())
                                didBoneInfluence[_thisLayerUUID][iBone + 1] = true
                                isLinked = true
                                -- Quit after 1st bone, if custom mesh has been disabled #550401
                                if (noMesh) then -- todo: no clue what this means
                                    break
                                end
                            end
                        end
                    end

                    -- Allow influence by Bone if any Point is linked to that Bone (a bit rough)
                    local _meshLayer = moho:LayerAsVector(_thisLayer)
                    local _mesh = layerIsWarped and warpMesh or (_meshLayer and _meshLayer:Mesh())
                    noMeshBones = noMeshBones or (_mesh and _mesh:AllPointsUnbound())

                    if (_mesh and not noMesh) then
                        if layerIsWarped then
                            -- Warp Mesh
                            for iMeshPoint = 0, _mesh:CountPoints() - 1 do -- todo Shapes vis?
                                local bindID = _mesh:Point(iMeshPoint).fParent
                                if (bindID > -1) then
                                    layerPointInfluence[_thisLayerUUID][iMeshPoint + 1] = bindID
                                    -- dprint(" Warp influence: Point Binding: p[", iMeshPoint, "] -> ", skel:Bone(bindID):Name())
                                end
                            end
                        else
                            -- normal Point Bind                                                                     -- _thisLayer:LayerType() == MOHO.LT_VECTOR
                            for iMeshPoint = 0, _mesh:CountPoints() - 1 do                                   -- todo Shapes vis?
                                local bindID = _mesh:Point(iMeshPoint).fParent
                                if (bindID > -1) and (not didBoneInfluence[_thisLayerUUID][bindID + 1]) then -- todo perf (pre Bones)
                                    table.insert(layerBoneInfluence[_thisLayerUUID], bindID)
                                    -- dprint(" Norm influence: Point Binding: p[", iMeshPoint, "] -> ", skel:Bone(bindID):Name(), " L: ", _thisLayerName)
                                    didBoneInfluence[_thisLayerUUID][bindID + 1] = true
                                end
                            end
                        end
                    end

                    -- Flexi Bind ...?
                    if not isLinked or layerIsWarped then
                        if (_parentBindID == -2) then -- Not forced Flexi
                            -- dprint(" pre influence: Flexi Bind Lay: ", 0)
                            table.insert(layerBoneInfluence[_thisLayerUUID], 0)
                            didBoneInfluence[_thisLayerUUID][0 + 1] = true
                        end
                    end
                end
            end

            -- Get Bone Influencers for this layer (todo masked layers?)
            -- ParentBone (LayerAsWhole): -1 for unbound, -2 weird flexi-bind as whole, -3 Warp (Images) -- then Points & Subsets etc.
            layerBoneInfluence[thisLayerUUID] = {}
            local warpParentBindID = warpLayer and ti(warpLayer:LayerParentBone()) or -1
            if (layerIsRigged or warpIsRigged) and not layerUnbound then -- temp out for now #5410 back in (conflict with deBone)
                -- dprint("(layerIsRigged or warpIsRigged)")
                -- local isNonFlexi = false
                if warpLayer and warpIsRigged then -- #550414 When/Why this out? .. back #550422 - @DanceSkel arms not working
                    -- Use Warp Layer in place of Content Layer, but use Content Layer UUID
                    GetBoneInfluence(warpLayer, thisLayerUUID, warpParentBindID)
                else
                    -- 'normal' layer
                    GetBoneInfluence(thisLayer, thisLayerUUID, parentBindID)
                end
                -- TODO: Get BoneInfluence needs to check for Warp

                local function GetMySubInfluence(_thisLayer)
                    _thisLayer = moho:LayerAsGroup(_thisLayer)
                    for i = _thisLayer:CountLayers() - 1, 0, -1 do
                        local subLayer = _thisLayer:Layer(i)
                        if (subLayer:IsVisible()) then
                            local subBindID = ti(subLayer:LayerParentBone()) or -1
                            GetBoneInfluence(subLayer, subLayer:UUID(), subBindID) -- [x] ignore Parent binding? or add to mix
                            for _, boneID in ipairs(layerBoneInfluence[subLayer:UUID()]) do
                                -- dprint("-- inherit bone influence - id: ", boneID, " for layer: ", subLayer:Name())
                                if not didBoneInfluence[thisLayerUUID][boneID + 1] then
                                    table.insert(layerBoneInfluence[thisLayerUUID], boneID)
                                    didBoneInfluence[thisLayerUUID][boneID + 1] = true
                                end
                            end
                            if subLayer:IsGroupType() then -- todo: exclude bone groups
                                GetMySubInfluence(subLayer)
                            end
                        end
                    end
                end

                if params.is_masked and (#layerBoneInfluence[thisLayerUUID] == 0) then -- not layerIsBoneLinked and
                    -- dprint("  ** isMaskedGroup: ", thisLayerName)
                    GetMySubInfluence(thisLayer)
                    -- dprint("  ** now isInfluMaskedGroup: ", thisLayerName, " - BoneInfluence: ", dump(layerBoneInfluence[thisLayerUUID]))
                end
                -- end

                -- Assign all non-zero strentgh bones - if no other binding
                if (not noBones and not noMeshBones and not layerUnbound and #layerBoneInfluence[thisLayerUUID] == 0) then -- not layerIsBoneLinked and not  and parentBindID ~= -1 Problemo How know if Released Bone&points
                    for iBone = 0, boneCount - 1 do
                        if (skel:Bone(iBone).fStrength > 0) then
                            table.insert(layerBoneInfluence[thisLayerUUID], iBone)
                            -- dprint(" influence: Flexi Binding (Any): ", iBone, " @ ", parentBindID)
                        end
                    end
                end
            end

            -- Get Morph Targets
            -- We save the Smart Bone Actions that will eventually be Morph Targets, so we can bake
            -- them during bone action processing. They'll only become morph targets during geometry processing
            if warpLayer and layerIsWarped then
                for iAction = 0, warpLayer:CountActions() - 1 do
                    local actionName = warpLayer:ActionName(iAction)
                    if (actionName ~= self.DEFAULT_TAKE) and (warpLayer:ActionDuration(actionName) > 0) then
                        warpLayer:ActivateAction(actionName)
                        local pointMotionFrames = {}
                        GetKeyedFrames(warpLayer, actionName, CHANNEL_POINT, CHANNEL_POINT + 1, pointMotionFrames, {
                            type = "point_motion"
                        })
                        local lastFrame = 0
                        for when, _ in pairs(pointMotionFrames[actionName] and
                            pointMotionFrames[actionName][warpLayer:UUID()] or {}) do
                            lastFrame = math.max(lastFrame, when)
                        end
                        if lastFrame > 0 then
                            local warpLayerUUID = warpLayer:UUID()
                            layerMorphTargets[warpLayerUUID] = layerMorphTargets[warpLayerUUID] or {}
                            layerMorphTargets[warpLayerUUID][actionName] = lastFrame
                        end
                    end
                end
            end
        end

        local function ProcessLayer(thisLayer, params)
            thisLayer = thisLayer --- @type MOHO.MohoLayer
            local thisLayerUUID = thisLayer:UUID()
            local thisLayerName = thisLayer:Name()
            dprintf("-- Process Layer: %s @ z: %.4f", thisLayerName, zOffset)

            -- Render the Image Texture
            local img = layerImages[thisLayerUUID]

            -- per layer options
            local isBlend = HasUserTag(thisLayer, "gltf_blend", params._is_blend or params.is_blend)
            local noMesh = HasUserTag(thisLayer, "gltf_nomesh", params.no_mesh or self.noMesh)           -- Disable 'custom' mesh for this layer
            local noWarp = HasUserTag(thisLayer, "gltf_nowarp", params.no_warp or self.noWarp)           -- Disable Warp layers for this layer
            local doSkinned = HasUserTag(thisLayer, "gltf_skinned", params.do_skinned or self.doSkinned) -- Force Skinned Mesh on skinnable (ignore 1Bone)

            local parentType = params.parent_type
            local boneLayer, skel, boneCount, layerIsRigged, parentBindID, layerIsBound, boneLayerUUID
            local groupBind = params.group_bind

            -- If Parent is bound and (not a functional bone group) then inherit bindings
            if groupBind and parentType ~= self.PARENTTYPE_BONES then
                -- dprint_("-- Layer Inherit Bindings: ", thisLayerName, self.PARENTTYPES[parentType], tostring(groupBind))
                boneLayer = groupBind.layer
                skel = groupBind.skel
                boneCount = groupBind.count
                layerIsRigged = true
                parentBindID = groupBind.id
                layerIsBound = true
                boneLayerUUID = groupBind.uuid
            else
                -- dprint_("-- Layer Gather Bindings: ", thisLayerName, self.PARENTTYPES[parentType], tostring(groupBind))
                boneLayer = thisLayer:ControllingBoneLayer()
                skel = thisLayer:ControllingSkeleton()
                boneCount = skel and skel:CountBones() or 0
                layerIsRigged = boneCount > 0 -- todo more checks
                parentBindID = layerIsRigged and ti(thisLayer:LayerParentBone()) or
                    -1                        -- Could be set prev, even if not current in bone group
                parentBindID = parentBindID < boneCount and parentBindID or
                    -1                        -- potential issue with changed rig
                layerIsBound = parentBindID > -1
                boneLayerUUID = boneLayer and boneLayer:UUID()
            end

            local layerIsWarped = false -- Warp/Quad
            local layerIsMesh3D = false
            local warpMesh
            local thisOrigin = thisLayer:Origin()
            local thisOffset = params.offset or {
                x = 0,
                y = 0
            }

            -- todo: needs review
            local function GetSubWarpLayer(_thisLayer, _thisLayerUUID)
                -- dprint("  ** GetSubWarpLayer: ", _thisLayer:Name())
                _thisLayer = moho:LayerAsGroup(_thisLayer)
                for i = _thisLayer:CountLayers() - 1, 0, -1 do
                    local subLayer = _thisLayer:Layer(i)
                    if (subLayer:IsVisible()) then
                        if subLayer:IsGroupType() then -- todo: exclude bone groups
                            -- GetSubWarpLayer(subLayer, _thisLayerUUID) -- reuse same UUID
                        else
                            -- -- todo if not warplayer
                            local _warpLayer = subLayer:GetWarpLayer()
                            -- -- _warpLayer = _warpLayer and moho:LayerAsVector(_warpLayer)
                            if _warpLayer then
                                --     layerWarpInfluence[_thisLayerUUID][_warpLayer:UUID()] = layerWarpInfluence[_thisLayerUUID][_warpLayer:UUID()] and
                                --         layerWarpInfluence[_thisLayerUUID][_warpLayer:UUID()] + 1 or 1
                                -- layerWarpInfluence[_thisLayerUUID] = _warpLayer -- Lazy! Todo more (most popular etc.)
                                return _warpLayer
                            end
                        end
                    end
                end
            end

            local warpIsRigged, warpLayer
            if (not params.is_masked) then
                warpLayer = thisLayer:GetWarpLayer()
            else
                -- Get what warp layer is influencing the sublayers
                warpLayer = GetSubWarpLayer(thisLayer, thisLayerUUID) -- uses first found
            end
            warpLayer = (not noWarp) and warpLayer and moho:LayerAsVector(warpLayer)
            if (warpLayer and not noMesh) then -- todo: Needs triangulation check .. > 3 points? ... and warpLayer:ContinuousTriangulation() see Kukalan not contnuous
                -- dprint("  ** has WarpLayer: ", warpLayer and warpLayer:Name())
                layerIsWarped = true
                warpMesh = warpLayer:Mesh()
                local warpSkel = warpLayer:ControllingSkeleton()
                warpIsRigged = (warpSkel and warpSkel:CountBones() or 0) > 0
            end

            if img then
                -- dprint("Process Layer: hasImage")
                local thisName = "L|" .. img.thisName
                local imageNode = {
                    [ndx("name")] = img.thisName,
                    mimeType = "image/png",
                    uri = img.filename .. ".png" -- uri (relative), data or bufferView
                }
                table.insert(imagesNode, imageNode)

                local textureNode = {
                    sampler = 0, -- optional (used for clamping -- custom meshes)
                    source = meshCounter
                }
                table.insert(texturesNode, textureNode)

                local materialNode = {
                    alphaMode = isBlend and "BLEND" or "MASK", -- "MASK" "BLEND" "OPAQUE"
                    doubleSided = true,
                    [ndx("name")] = img.thisName,
                    pbrMetallicRoughness = {
                        baseColorTexture = {
                            index = meshCounter
                        },
                        metallicFactor = 0,
                        roughnessFactor = 0.5 -- defo == 1
                    },
                    extensions = {
                        KHR_materials_unlit = {}
                    }
                }
                table.insert(materialsNode, materialNode)

                ----------------------------------------
                -- = Determine Bone Influence
                ----------------------------------------
                layerIsRigged = layerIsRigged and (layerIsBound or (#layerBoneInfluence[thisLayerUUID] > 0))
                -- dprint(dump(layerBoneInfluence[thisLayerUUID] ))

                dprintf("  ? Single Bone Influence ? pbID: %s == %s, layrBnd: %s, layrWrp: %s, #layrBInfl: %s >> %s",
                    parentBindID, thisLayer:LayerParentBone(), layerIsBound, layerIsWarped,
                    layerIsRigged and #layerBoneInfluence[thisLayerUUID], dump(layerBoneInfluence[thisLayerUUID]))

                -- if only one bone influence, then 'layer bind' to that bone
                if (layerIsRigged and (not layerIsBound) and not layerIsWarped and #layerBoneInfluence[thisLayerUUID] ==
                        1) then
                    parentBindID = ti(layerBoneInfluence[thisLayerUUID][1]) or -1
                    layerIsBound = true
                    -- dprintf("    > Single Bone Influence: %s, %s,  %s, %s >> %s", parentBindID, thisLayer:LayerParentBone(), layerIsBound,
                    --     #layerBoneInfluence[thisLayerUUID], dump(layerBoneInfluence[thisLayerUUID]))
                end
                local nodeNode, parentChilds = {}, {}
                local parentChildsID = -1
                local parentChildsType = self.CHILDSTYPE_NONE
                local localGridDensity = GetUserTagInt(thisLayer, "gltf_gridDensity", false, self.MIN_GLTF_GRID_DENSITY,
                    self.MAX_GLTF_GRID_DENSITY)
                local gridDensity = (layerIsBound or (not layerIsRigged)) and (localGridDensity or math.max(img.pixW, img.pixH)) or
                    (localGridDensity or (1000.0/self.GRID_DENSITY))
                local layerIsSkinned = layerIsRigged and not (layerIsBound and not doSkinned)
                local gridSizeW, gridSizeH = math.ceil(img.pixW/gridDensity), math.ceil(img.pixH/gridDensity)
                ----------------------------------------
                -- = Mesh Vertex & Texture positions (Indices, Positions, TextureCoords)
                ----------------------------------------

                local pIndxLen, pPosLen, pTxtrLen = 0, 0, 0
                local indices = {}
                -- local indices                = { 0, 1, 2, 1, 3, 2 }                                   -- scalar
                -- local position                       = { { 0, 0, 0 }, { .5, 0, 0 }, { 0, 1, 0 }, { .5, 1, 0 } } -- vec3 ? Todo this is simple rect
                local cellW, cellH = img.w / gridSizeW, img.h / gridSizeH
                local cellWraw, cellHraw = img.rawW / gridSizeW, img.rawH / gridSizeH

                -- #SC540907
                local pos, raw = LM.Vector3:new_local(), LM.Vector2:new_local() -- #541031 vec3
                pos:Set(img.rawX, img.rawY, img.rawZ)
                raw:Set(img.rawX, img.rawY)
                local texture0 = {} -- {{ 0, 1 }, { 1, 1 }, { 0, 0 }, { 1, 0 } } -- vec2
                local pIndxData, pPosData, pTxtrData = "", "", ""
                local pMorphData = {}
                local minPos, maxPos = {}, {}
                local posraw = {} -- raw positions
                local dWidth = 12 -- 3 floats * 4 bytes each

                local meshNode = {
                    [ndx("name")] = img.thisName,
                    primitives = { {
                        indices = -1,
                        attributes = {
                            POSITION = -1,
                            TEXCOORD_0 = -1
                        },
                        material = meshCounter
                    } }
                }
                table.insert(meshesNode, meshNode)

                local pcount = 0
                nodeNode = {
                    [ndx("name")] = thisName,
                    mesh = meshCounter
                }

                local lmtx, _mtx = LM.Matrix:new_local(), LM.Matrix:new_local() -- layer, temp

                -- local layer Rot
                local poseRotate = {
                    x = thisLayer.fRotationX:GetValue(frame00),
                    y = thisLayer.fRotationY:GetValue(frame00),
                    z = thisLayer.fRotationZ:GetValue(frame00)
                }

                local function SetPoseTransforms(_thisLayer, mtx, onlyMe)
                    if _thisLayer and (_thisLayer ~= boneLayer) then
                        if not onlyMe then
                            SetPoseTransforms(_thisLayer:Parent(), mtx)
                        end -- top down

                        if (_thisLayer:Parent()) then
                            _thisLayer:GetLayerTransform(frame00, _mtx, mohodoc)
                        else
                            _thisLayer:GetFullTransform(frame00, _mtx, nil) -- no Cam (top layer)
                        end

                        local _pos = _mtx:GetTranslation()
                        mtx:Translate(-_pos.x / 2, -_pos.y / 2, -_pos.z / 2) -- pre halve overall Translate
                        mtx:Multiply(_mtx)

                        -- dprintf("    SetPoseTrans: ⤴️ %s -- %.3f, %.3f, %.0f%%, %.0f%%, %.1f°", _thisLayer:Name(),
                        --     _pos.x, _pos.y, _poseScl.x * 100, _poseScl.y * 100, math.deg(_poseRotZ))
                    end
                end

                local flipH, flipV
                if layerHFlip[self.DEFAULT_TAKE] and layerHFlip[self.DEFAULT_TAKE][thisLayerUUID] and
                    layerHFlip[self.DEFAULT_TAKE][thisLayerUUID][zero10M] then
                    -- dprint_("  HFlip00: ", thisLayerName)
                    flipH = true
                end
                if layerVFlip[self.DEFAULT_TAKE] and layerVFlip[self.DEFAULT_TAKE][thisLayerUUID] and
                    layerVFlip[self.DEFAULT_TAKE][thisLayerUUID][zero10M] then
                    -- dprint_("  VFlip00: ", thisLayerName)
                    flipV = true
                end

                if layerIsRigged or layerIsWarped then
                    -- Get all transforms after bone / top layer
                    SetPoseTransforms(thisLayer, lmtx) -- local (Can grab from Matrix?)
                end

                -----------------
                -- Create Texture Mesh: Moho (custom) mesh, Mesh3D (~FBX) or Simple Grid
                -----------------

                local mesh3D = img.mesh3D
                layerIsMesh3D = mesh3D ~= nil
                if (warpLayer and layerIsWarped) then -- layerIsWarped already depends on warpLayer .. redundant?
                    local ptPos, wpPos = LM.Vector2:new_local(), LM.Vector2:new_local()
                    local xoff, yoff, zoff
                    local wmtx = LM.Matrix:new_local()
                    local imtx = LM.Matrix:new_local()
                    SetPoseTransforms(warpLayer, wmtx)
                    imtx:Set(lmtx)
                    imtx:Invert()

                    imtx:Multiply(wmtx)
                    imtx:Scale(.5, .5, 1)

                    pcount = ti(warpMesh:CountPoints()) or 0
                    dprint("  @@@@ Warp Layer (mesh points): ", thisLayerName, " {", warpLayer:Name(), "} -- pts#",
                        pcount)

                    zoff = zOffset
                    for i = 0, pcount - 1 do
                        ptPos = warpMesh:Point(i).fAnimPos:GetValue(frame00)
                        wpPos:Set(ptPos.x / 2, ptPos.y / 2)

                        imtx:Transform(ptPos)
                        wmtx:Transform(wpPos)
                        xoff, yoff = wpPos.x, wpPos.y
                        local xoffpst, yoffpst = ptPos.x, ptPos.y

                        table.insert(posraw, {
                            x = xoff,
                            y = yoff,
                            z = 0
                        })
                        pPosData = pPosData .. string.pack("<fff", xoff, yoff, zoff)
                        pPosLen = pPosLen + dWidth
                        if (i == 0) then
                            minPos[1], maxPos[1] = xoff, xoff
                            minPos[2], maxPos[2] = yoff, yoff
                            minPos[3], maxPos[3] = zoff, zoff
                        else
                            minPos[1] = math.min(minPos[1], xoff)
                            maxPos[1] = math.max(maxPos[1], xoff)
                            minPos[2] = math.min(minPos[2], yoff)
                            maxPos[2] = math.max(maxPos[2], yoff)
                            minPos[3] = math.min(minPos[3], zoff)
                            maxPos[3] = math.max(maxPos[3], zoff)
                        end

                        local textureX = (xoffpst - img.cx) / img.cw
                        local textureY = 1 - ((yoffpst - img.cy) / img.ch)
                        table.insert(texture0, { textureX, textureY }) -- relative 0-1 texture/imgage wdith, height. 0,0 is top left
                    end

                    -- Get Shape Points (Triangles/Quads)
                    local shapeCount = 0
                    local triCount = 0
                    local quadCount = 0
                    local pointCount = warpMesh:CountPoints()
                    for i = 0, warpMesh:CountShapes() - 1 do
                        local shape = warpMesh:Shape(i)
                        if ((shape:CountPoints() == 3) and warpLayer:IsShapeClosed(shape) and (shape.fHasFill == true)) then
                            -- dprintf("  TriID: " .. shape:Name() .. ", #Edge: " .. shape:CountEdges())
                            table.insert(indices, shape:GetPoint(0))
                            table.insert(indices, shape:GetPoint(1))
                            table.insert(indices, shape:GetPoint(2))
                            shapeCount = shapeCount + 1
                            triCount = triCount + 1
                        elseif ((shape:CountPoints() == 4) and warpLayer:IsShapeClosed(shape) and
                                (shape.fHasFill == true)) then
                            -- Quad: todo sharp corners, 1st == last
                            -- dprintf("  QuadID: " .. shape:Name() .. ", #Edge: " .. shape:CountEdges())

                            -- ReOrder the Shape Edge List correctly
                            local edgeList = {}
                            for j = 0, 3 do
                                local curveID, segID = -1, -1
                                ---@diagnostic disable-next-line: cast-local-type
                                curveID, segID = shape:GetEdge(j, curveID, segID)
                                local curve = warpMesh:Curve(curveID + 0)
                                local pid1 = warpMesh:PointID(curve:Point(segID + 0))
                                local pid2 = warpMesh:PointID(curve:Point((segID + 1) % pointCount))
                                edgeList[j + 1] = {
                                    p1 = pid1,
                                    p2 = pid2
                                }
                                -- dprintf(" orig_os_rename Edge [#%d --> %d]", pid1, pid2)
                            end

                            for j = 1, #edgeList - 1 do
                                local e1, e2 = edgeList[j], edgeList[j + 1]
                                if e1.p2 ~= e2.p1 and e1.p2 ~= e2.p2 then
                                    for k = j + 2, #edgeList do
                                        local e3 = edgeList[k]
                                        if e1.p2 == e3.p1 then
                                            -- dprintf("  Edge [%d --> %d] swap", e3.p1, e3.p2)
                                            edgeList[k], edgeList[j + 1] = edgeList[j + 1], edgeList[k]
                                            break
                                        elseif e1.p2 == e3.p2 then
                                            -- dprintf("  Edge [%d --> %d] swap+", e3.p1, e3.p2)
                                            e3.p1, e3.p2 = e3.p2, e3.p1
                                            edgeList[k], edgeList[j + 1] = edgeList[j + 1], edgeList[k]
                                            break
                                        end
                                    end
                                elseif e1.p2 ~= e2.p1 then
                                    -- dprintf("  Edge [%d --> %d] reversed", e2.p1, e2.p2)
                                    e2.p1, e2.p2 = e2.p2, e2.p1
                                end
                            end
                            -- dprintf("  sort EdgeList: %s", dump(edgeList))

                            -- Break Quad into 2 Tri's
                            if (shape:Name():find("%f[%w_]gltf_flip%f[^%w_]")) then -- gltf_flip - fix dodgy shapes
                                table.insert(indices, edgeList[1].p1)
                                table.insert(indices, edgeList[2].p1)
                                table.insert(indices, edgeList[4].p1)
                                -- dprintf("f0: %d -- %d, %d, %d", shapeCount, edgeList[1].p1, edgeList[2].p1, edgeList[4].p1)

                                table.insert(indices, edgeList[2].p1)
                                table.insert(indices, edgeList[3].p1)
                                table.insert(indices, edgeList[4].p1)
                                -- dprintf("f0: %d -- %d, %d, %d", shapeCount, edgeList[2].p1, edgeList[3].p1, edgeList[4].p1)
                            else
                                table.insert(indices, edgeList[1].p1)
                                table.insert(indices, edgeList[2].p1)
                                table.insert(indices, edgeList[3].p1)
                                -- dprintf("t1: %d -- %d, %d, %d", shapeCount, edgeList[1].p1, edgeList[2].p1, edgeList[3].p1)

                                table.insert(indices, edgeList[1].p1)
                                table.insert(indices, edgeList[3].p1)
                                table.insert(indices, edgeList[4].p1)
                                -- dprintf("t1: %d -- %d, %d, %d", shapeCount, edgeList[1].p1, edgeList[3].p1, edgeList[4].p1)
                            end
                            shapeCount = shapeCount + 1
                            quadCount = quadCount + 1
                        end
                    end
                    -- dprintf("  Warp Layer [%s] (tri:%d, quad:%d shapes) == #%d", warpLayer:Name(), triCount, quadCount, shapeCount)

                    -- Get Morph Targets
                    local warpLayerUUID = warpLayer:UUID()
                    if layerMorphTargets[warpLayerUUID] then
                        for actionName, lastFrame in pairs(layerMorphTargets[warpLayerUUID]) do
                            if (actionName ~= self.DEFAULT_TAKE) and (warpLayer:ActionDuration(actionName) > 0) then
                                warpLayer:ActivateAction(actionName)
                                local morphTargetData = ""
                                -- todo: remove Magic Numbers
                                local minDrag = { 9999.0, 9999.0, 0.0 }
                                local maxDrag = { -9999.0, -9999.0, 0.0 }
                                if lastFrame > 0 then
                                    local mesh = warpLayer:Mesh()
                                    local pcount = ti(mesh:CountPoints()) or 0
                                    local wmtx = LM.Matrix:new_local()
                                    SetPoseTransforms(warpLayer, wmtx)
                                    for i = 0, pcount - 1 do
                                        local ptAtFrame = mesh:Point(i).fAnimPos:GetValue(lastFrame)
                                        local pt00 = mesh:Point(i).fAnimPos:GetValue(frame00)
                                        wmtx:Transform(ptAtFrame)
                                        wmtx:Transform(pt00)
                                        local xOffset = (ptAtFrame.x - pt00.x) / 2
                                        local yOffset = (ptAtFrame.y - pt00.y) / 2
                                        morphTargetData = morphTargetData .. string.pack("<fff", xOffset, yOffset, 0.0)
                                        minDrag[1] = math.min(minDrag[1], xOffset)
                                        maxDrag[1] = math.max(maxDrag[1], xOffset)
                                        minDrag[2] = math.min(minDrag[2], yOffset)
                                        maxDrag[2] = math.max(maxDrag[2], yOffset)
                                    end
                                    table.insert(pMorphData, {
                                        name = actionName,
                                        data = morphTargetData,
                                        min = minDrag,
                                        max = maxDrag,
                                        len = #morphTargetData
                                    })
                                    warpLayer:ActivateAction("")
                                end
                            end
                        end
                    end
                elseif (mesh3D and mesh3D:CountFaces() > 0) then -- layerIsMesh3D
                    -- 3D (2D) Mesh
                    local ptPos = LM.Vector3:new_local()
                    local xoff, yoff, zoff
                    pcount = ti(mesh3D:CountPoints()) or 0
                    local faceCount = mesh3D:CountFaces()
                    local numP = mesh3D:Face(0).numP
                    dprintf("  @@@@ Create 3D Mesh: %s [pts: %d, fcs: %d, num: %d]", thisLayerName, pcount, faceCount,
                        numP)

                    -- Add Vertex (points)
                    zoff = zOffset
                    for ptID = 0, pcount - 1 do
                        ptPos = mesh3D:Point(ptID)
                        ptPos.x = ptPos.x / 2
                        ptPos.y = ptPos.y / 2
                        local xoffpre, yoffpre = ptPos.x, ptPos.y
                        if (layerIsRigged) then
                            lmtx:Transform(ptPos)
                        else
                            if flipH then
                                ptPos.x = -ptPos.x
                            end
                            if flipV then
                                ptPos.y = -ptPos.y
                            end
                        end

                        if layerIsRigged and not layerIsSkinned then
                            xoff, yoff = -thisOrigin.x / 2 + ptPos.x, -thisOrigin.y / 2 + ptPos.y
                        else
                            xoff, yoff = ptPos.x, ptPos.y
                        end

                        table.insert(posraw, {
                            x = xoff,
                            y = yoff,
                            z = zoff
                        })
                        pPosData = pPosData .. string.pack("<fff", xoff, yoff, zoff) -- FLOAT (4) x3
                        if (pPosLen == 0) then
                            minPos[1], maxPos[1] = xoff, xoff
                            minPos[2], maxPos[2] = yoff, yoff
                            minPos[3], maxPos[3] = zoff, zoff
                        else
                            minPos[1] = math.min(minPos[1], xoff)
                            maxPos[1] = math.max(maxPos[1], xoff)
                            minPos[2] = math.min(minPos[2], yoff)
                            maxPos[2] = math.max(maxPos[2], yoff)
                            minPos[3] = math.min(minPos[3], zoff)
                            maxPos[3] = math.max(maxPos[3], zoff)
                        end
                        pPosLen = pPosLen + dWidth

                        local textureX = (xoffpre - img.cx) / img.cw
                        local textureY = 1 - ((yoffpre - img.cy) / img.ch)
                        table.insert(texture0, { textureX, textureY }) -- relative 0-1 texture/image wdith, height. 0,0 is top left
                    end

                    -- Add Faces (Tri's)
                    for faceID = 0, faceCount - 1 do
                        local face = mesh3D:Face(faceID) -- ?TODO Check numP?
                        -- dprintf("NumP: f%d - #%d (%d, %d, %d)", faceID, face.numP, face.p1, face.p2, face.p3)
                        table.insert(indices, face.p1)
                        table.insert(indices, face.p2)
                        table.insert(indices, face.p3)
                    end
                else
                    -- Create simple Grid Mesh
                    local ptPos = LM.Vector3:new_local()
                    local xoff, yoff
                    dprintf("  @@@@ Create Grid Mesh: %s (%s, %s) isRig:%s isSkin:%s -- wh: %.2f, %.2f - whRaw: %.2f, %.2f",
                        thisLayerName, gridSizeW, gridSizeH, layerIsRigged, layerIsSkinned, cellW, cellH, cellWraw, cellHraw)
                    pcount = ti((gridSizeW + 1) * (gridSizeH + 1)) or 0

                    -- dprintf_("  ^v Grid_pre: %.4f, %.4f -- isRig: %s", raw.x, raw.y, layerIsRigged)
                    for row = gridSizeH, 0, -1 do
                        for col = 0, gridSizeW do
                            ptPos:Set(raw.x + (col * cellWraw), raw.y + (row * cellHraw), 0)
                            -- dprintf_("  vv Grid_pre: %.4f, %.4f", ptPos.x, ptPos.y)
                            if (layerIsRigged) then   -- #550329 and not layer IsBound out for NighBoy_army 1Bo
                                lmtx:Transform(ptPos) -- #550327 for rigged meshes
                            else
                                if flipH then
                                    ptPos.x = -ptPos.x
                                end
                                if flipV then
                                    ptPos.y = -ptPos.y
                                end
                            end

                            -- dprintf_("  ^^ Grid_pst: %.4f, %.4f", ptPos.x, ptPos.y)
                            if layerIsSkinned then -- layerIsSkinned
                                xoff, yoff = ptPos.x, ptPos.y
                            elseif layerIsRigged then
                                xoff, yoff = -thisOrigin.x / 2 + ptPos.x, -thisOrigin.y / 2 + ptPos.y
                            else
                                xoff, yoff = -thisOrigin.x / 2 + ptPos.x, -thisOrigin.y / 2 + ptPos.y
                            end
                            local zoff = pos.z + zOffset

                            table.insert(posraw, {
                                x = xoff,
                                y = yoff,
                                z = zoff
                            })
                            pPosData = pPosData .. string.pack("<fff", xoff, yoff, zoff) -- FLOAT (4) x3
                            if (pPosLen == 0) then
                                minPos[1], maxPos[1] = xoff, xoff
                                minPos[2], maxPos[2] = yoff, yoff
                                minPos[3], maxPos[3] = zoff, zoff
                            else
                                minPos[1] = math.min(minPos[1], xoff)
                                maxPos[1] = math.max(maxPos[1], xoff)
                                minPos[2] = math.min(minPos[2], yoff)
                                maxPos[2] = math.max(maxPos[2], yoff)
                                minPos[3] = math.min(minPos[3], zoff)
                                maxPos[3] = math.max(maxPos[3], zoff)
                            end
                            pPosLen = pPosLen + dWidth

                            -- triangles (split quads)
                            if (col < gridSizeW) and (row < gridSizeH) then
                                local baseIndex = (row * (gridSizeW + 1)) + col
                                table.insert(indices, baseIndex + 0)
                                table.insert(indices, baseIndex + 1)
                                table.insert(indices, baseIndex + gridSizeW + 2)

                                table.insert(indices, baseIndex + 0)
                                table.insert(indices, baseIndex + gridSizeW + 2)
                                table.insert(indices, baseIndex + gridSizeW + 1)
                            end

                            -- #530313 Use Texture Coordinates - was simple: table.insert(texture0, { col / gridSize, 1 - (row / gridSize) })
                            local textureX = ((col / gridSizeW) * img.tcScaleW) + img.tcOffX       -- + img.tcWarpOffX
                            local textureY = ((1 - (row / gridSizeH)) * img.tcScaleH) + img.tcOffY -- + img.tcWarpOffY

                            table.insert(texture0, { textureX, textureY })                        -- relative 0-1 texture/image wdith, height. 0,0 is top left
                        end
                    end
                end

                -- Create glTF Geometry/Texture structure
                -----------------------------------------------
                local fmt = string.rep("H", #indices)
                pIndxData = pIndxData .. string.pack("<" .. fmt, table.unpack(indices)) -- U_SHORT (2) x6
                pIndxLen = #indices * self.SHORT_WIDTH
                dWidth = #texture0[1] * self.FLOAT_WIDTH
                for _, data in ipairs(texture0) do
                    pTxtrLen = pTxtrLen + dWidth
                    pTxtrData = pTxtrData .. string.pack("<ff", table.unpack(data)) -- FLOAT (4) x2
                end

                table.insert(geometryData, {
                    pIndxLen = pIndxLen,
                    pIndxData = pIndxData,
                    pPosLen = pPosLen,
                    pPosData = pPosData,
                    pTxtrLen = pTxtrLen,
                    pTxtrData = pTxtrData,
                    accessor = #accessorsNode + 1
                })

                meshNode.primitives[1].indices = #accessorsNode
                geomIndxByteOffset = AddAccessor("Ind: " .. img.thisName, #indices, geomIndxByteOffset, self.U_SHORT,
                    self.TYPE_SCALAR)

                meshNode.primitives[1].attributes.POSITION = #accessorsNode
                geomPosByteOffset = AddAccessor("Pos: " .. img.thisName, pcount, geomPosByteOffset, self.FLOAT,
                    self.TYPE_VEC3)
                accessorsNode[#accessorsNode].min = minPos
                accessorsNode[#accessorsNode].max = maxPos

                meshNode.primitives[1].attributes.TEXCOORD_0 = #accessorsNode
                geomTxtrByteOffset = AddAccessor("TX0" .. ": " .. img.thisName, pcount, geomTxtrByteOffset, self.FLOAT,
                    self.TYPE_VEC2)

                for _, morph in ipairs(pMorphData) do
                    if not meshNode.primitives[1].targets then
                        meshNode.primitives[1].targets = {}
                    end
                    local target = {}
                    table.insert(meshNode.primitives[1].targets, target)
                    target.POSITION = #accessorsNode
                    morphByteOffset = AddAccessor("Morph: " .. morph.name .. " - " .. img.thisName, pcount,
                        morphByteOffset, self.FLOAT, self.TYPE_VEC3)
                    accessorsNode[#accessorsNode].min = morph.min
                    accessorsNode[#accessorsNode].max = morph.max

                    geometryData[#geometryData].pMorphLen = (geometryData[#geometryData].pMorphLen or 0) + morph.len
                    geometryData[#geometryData].pMorphData =
                        (geometryData[#geometryData].pMorphData or "") .. morph.data
                    geometryData[#geometryData].pMorphCount = (geometryData[#geometryData].pMorphCount or 0) + 1
                end

                -- Populate Joint data for this Layer
                -----------------------------------------------
                if layerIsBound and not doSkinned then -- 1Bone Binding (excl. Custom meshed)
                    dprintf("  ** 1 Bone Bound: [%s]", skel:Bone(parentBindID):Name())
                    local jointRef = boneJointMap[boneLayerUUID .. "#" .. parentBindID] + 1
                    local nodeRef = jointNodeMap[boneLayerUUID][jointRef] + 1
                    local dataRef = InvBoneMap[boneLayerUUID .. "#" .. parentBindID]
                    -- dprintf("LParent Ref Joint: %d  >  Node: %d [%s]", jointRef, nodeRef - 1, nodesNode[nodeRef].name)

                    local invBChildID = #nodesNode
                    table.insert(nodesNode, {
                        [ndx("name")] = "InvBG|" .. img.thisName,
                        children = {}
                    })

                    nodesNode[nodeRef].children = nodesNode[nodeRef].children or
                        {} -- add children[] to parent bone if not exist
                    table.insert(nodesNode[nodeRef].children, invBChildID)

                    local invBNode = nodesNode[invBChildID + 1]
                    parentChilds = invBNode.children
                    parentChildsType = self.CHILDSTYPE_GROUP

                    -- + Simulate Fake Inverse Bone Matrix Rotate
                    local invBindABS = invBindsABSData[dataRef]
                    local rotZ = invBindABS.r
                    img.invR = rotZ
                    -- dprintf("  Pose1BInvRA: %.2f°", math.deg(rotZ))
                    -- local poseQuat = GetQuaternion(poseRotate.x, poseRotate.y, poseRotate.z) -- rotZ
                    local poseQuat = GetQuaternion(0, 0, -rotZ)
                    if not (isSame(poseQuat.x) and isSame(poseQuat.y) and isSame(poseQuat.z) and isSame(poseQuat.w, 1)) then
                        invBNode.rotation = { poseQuat.x, poseQuat.y, poseQuat.z, poseQuat.w } -- #550805 try anti invB Group (as this messes with Trans anim)
                    end

                    local invBindMat = invBindsData[dataRef]
                    img.invX, img.invY, img.invZ = invBindMat[13], invBindMat[14],
                        invBindMat[15] -- Parent Bone 4x4 matrix
                    -- local thisInvX, thisInvY, thisInvZ = thisOrigin.x / 2 + this Offset.x / 2 -invBindABS.x / 2, -invBindABS.y / 2, 0

                    -- InvBind Group
                    local thisInvX = -invBindABS.x / 2 -- - thisOrigin.x / 2
                    local thisInvY = -invBindABS.y / 2 -- - thisOrigin.y / 2
                    local thisInvZ = 0
                    -- if not (isSame(img.invX) and isSame(img.invY) and isSame(img.invZ)) then --#530320 out? Back in for switchbone - Faux InvB. #530331 +Z
                    if not (isSame(thisInvX) and isSame(thisInvY)) then
                        -- dprint("  Pose1BInvXY: ", thisInvX, thisInvY)
                        invBNode.translation = { thisInvX, thisInvY, thisInvZ } -- #530324 (left in for InvBindMatrix) -- try anti invB Group
                    end
                    dprintf("  invB»L #%d:  %.4f %.4f %.4f -- %.2f°", dataRef, thisInvX, thisInvY, thisInvZ,
                        math.deg(-rotZ))

                    -- Local Layer Orgin
                    thisInvX = thisOrigin.x / 2 -- (also -thisOrigin to Texture offset)
                    thisInvY = thisOrigin.y / 2
                    img.oriX, img.oriY = thisInvX, thisInvY
                    if not (isSame(thisInvX) and isSame(thisInvY)) then
                        -- dprint("  Pose1BOriXY: ", thisInvX, thisInvY)
                        nodeNode.translation = { thisInvX, thisInvY, thisInvZ }
                    end
                else                                        -- Multi Bone Binding (Meshed)
                    --
                    if (layerIsRigged or warpIsRigged) then -- or warpIsRigged #550402 back in for Warp warping (i.e. kuk_wing)
                        dprint("  ** Layer Mesh & Bone Rigged: ", thisLayerName)
                        -- JOINTS_0 which joint/s (bone/s) in whole document should affect each vertex (0 Indexed)
                        -- WEIGHTS_0 how much each joint inflluences each vertex (Normalized. Must add up to 1)@

                        -- Only 4 joints per vertex are supported, if more reqd then JOINTS_1 and WEIGHTS_1 ... must be used
                        ----------

                        local pJointLen, pWeightLen = 0, 0
                        local joints0 = {}         -- { { -1, -1, -1, -1 }, { -1, -1, -1, -1 }, { -1, -1, -1, -1 }, { -1, -1, -1, -1 } }
                        local weight0 = {}         -- { { 1, 0, 0, 0 }, { 1, 0, 0, 0 }, { 1, 0, 0, 0 }, { 1, 0, 0, 0 } }
                        local jCount = layerBoneInfluence[thisLayerUUID] and #layerBoneInfluence[thisLayerUUID] or
                            -1                     -- #Joints
                        local vCount = (layerIsWarped or layerIsMesh3D) and pcount or
                            ti((gridSizeW + 1) * (gridSizeH + 1)) -- #Vertexes
                        local bm, lm = LM.Matrix:new_local(), LM.Matrix:new_local()

                        -- #550719 Use warpLayer if rigged, else thisLayer -> bone influence
                        local influencedLayer = (warpLayer and warpIsRigged) and warpLayer or thisLayer

                        boneLayer:GetFullTransform(frame00, bm, nil)
                        thisLayer:GetLayerTransform(frame00, lm, moho.document) -- Camera affect?

                        -- dprintf("  joints: #%i, %s", jCount, dump(layerBoneInfluence[thisLayerUUID], true))

                        -- Get bone positions  -- todo: Should be Once per Skeleton (predo)
                        if layerIsBound then
                            -- assign all Vertices to the first joint (forced Skinning)
                            for v = 1, vCount do
                                joints0[v] = { boneLayerUUID .. "#" .. parentBindID, -1, -1, -1 }
                                weight0[v] = { 1, 0, 0, 0 }
                            end
                        else
                            local skelBones = {}
                            for j = 1, jCount do
                                local boneID = layerBoneInfluence[thisLayerUUID][j]
                                local bone = skel:Bone(boneID)
                                skelBones[j] = {
                                    id = boneID,
                                    name = bone:Name()
                                }
                            end

                            -- Calculate the influence of each bone on each vertex
                            local vecPos = LM.Vector2:new_local()
                            local jMaxes = {}
                            influencedLayer:EnableFlexiBoneSubset() -- #550719 use influencedLayer (this or warp)
                            for v = 1, vCount do                    -- vertices
                                local pointBoneID = ti(layerPointInfluence[thisLayerUUID][v])
                                if (layerIsWarped and pointBoneID) then
                                    -- dprint("  Vertex Point Binded: ", v, " -> ", skel:Bone(pointBoneID):Name())
                                    joints0[v] = { boneLayerUUID .. "#" .. pointBoneID, -1, -1, -1 }
                                    weight0[v] = { 1, 0, 0, 0 }
                                else
                                    joints0[v] = { -1, -1, -1, -1 }
                                    weight0[v] = { 1, 0, 0, 0 }
                                    local influs, allWeights = {}, 0

                                    -- printf("  joints: #%s", jCount)
                                    for j = 1, jCount do
                                        local jBone = skelBones[j]
                                        vecPos:Set(posraw[v].x * 2, posraw[v].y * 2)
                                        -- #550419 New Function to calculate the bone influence for a vertex
                                        influs[j] = skel:BoneInfluence(jBone.id, vecPos, false)
                                        -- if v < 2 then dprintf("  BoneID: %d:%s, Influs: %f", j, jBone.name, influs[j]) end
                                        skelBones[j].influence = influs[j]
                                        -- else
                                        --     influs[j] = 1 --#550706 Case Points Bound to 2+ Bones w/ no Strengths. Set all equal
                                        -- end
                                    end

                                    local jointWeights = {}
                                    local jMax = 0
                                    for j = 1, jCount do
                                        if (influs[j] > self.MIN_BONE_INFLUENCE) then
                                            table.insert(jointWeights, {
                                                j = j,
                                                w = influs[j]
                                            })
                                            jMax = jMax + 1
                                        end -- #550419
                                    end
                                    table.insert(jMaxes, jMax)

                                    -- if (v < 2) then dprintf(" jMax: %d", jMax) end
                                    -- Sort to get Top (closest) 4
                                    -- dprint("  preJointWeights: ", dump(jointWeights))
                                    table.sort(jointWeights, function(a, b)
                                        return a.w > b.w
                                    end)
                                    -- dprint("  pstJointWeights: ", dump(jointWeights))
                                    jMax = math.min(jMax, 4)
                                    for j = 1, jMax do
                                        allWeights = allWeights + jointWeights[j].w
                                    end

                                    for j = 1, jMax do
                                        -- if (v < 2) then dprintf(" jMax: %d, Joint: j%d, w%.3f", j, jointWeights[j].j, jointWeights[j].w) end
                                        local jw = jointWeights[j]
                                        if (jMax ~= 1) then
                                            weight0[v][j] = (jw.w / allWeights) -- #5410 (1 - (dists[j] / allWeights) / (jCount - 1)) -- what if all dists == 0? todo -- or any of multi == 0 dist (100% weight)
                                        else
                                            weight0[v][j] = 1                   -- single boned mesh (only OK for Custom)
                                        end
                                        joints0[v][j] = boneLayerUUID .. "#" ..
                                            ti(layerBoneInfluence[thisLayerUUID][jw.j])
                                    end
                                end
                            end
                            influencedLayer:DisableFlexiBoneSubset()
                        end

                        -- dprintf("  jMaxes: %s", dump(jMaxes, true))
                        -- dprintf("  AllJointsOu: %s", dump(joints0))
                        -- dprintf("  AllWeightOu: %s", dump(weight0))

                        -- Populate glTF Joint/Weight data strctures
                        ----------------------------------------------

                        -- local weight0                 = { { 1, 0, 0, 0 }, { 1, 0, 0, 0 }, { 0.5, 0.5, 0, 0 }, { 1, 0, 0, 0 } }
                        local pJointData, pWeightData = "", ""
                        pJointLen = pJointLen + (#joints0 * 8)
                        for _, data in ipairs(weight0) do
                            pWeightLen = pWeightLen + 16
                            pWeightData = pWeightData .. string.pack("<ffff", table.unpack(data)) -- FLOAT (4)
                        end
                        table.insert(jointsData, {
                            pJointLen = pJointLen,
                            pWeightLen = pWeightLen,
                            pJointData = pJointData,
                            pWeightData = pWeightData,
                            accessor = #accessorsNode + 1,
                            weight0 = weight0, -- not needed -- just dbug
                            joints0 = joints0, -- < CC
                            meshName = thisName
                        })

                        -- local vCount = 4
                        meshNode.primitives[1].attributes.JOINTS_0 = #accessorsNode
                        local accessorJoint0Node = {
                            [ndx("name")] = "J0: " .. img.thisName,
                            bufferView = -1,
                            byteOffset = jointByteOffset,
                            componentType = self.U_SHORT,
                            count = vCount,
                            type = self.TYPE_VEC4
                        }
                        table.insert(accessorsNode, accessorJoint0Node)
                        jointByteOffset = jointByteOffset + self.SHORT_WIDTH * vCount * 4

                        meshNode.primitives[1].attributes.WEIGHTS_0 = #accessorsNode
                        local accessorWeight0Node = {
                            [ndx("name")] = "W0: " .. img.thisName,
                            bufferView = -1,
                            byteOffset = weightByteOffset,
                            componentType = self.FLOAT,
                            count = vCount,
                            type = self.TYPE_VEC4
                        }
                        table.insert(accessorsNode, accessorWeight0Node)
                        weightByteOffset = weightByteOffset + self.FLOAT_WIDTH * vCount * 4

                        nodeNode.skin = skinRefs[boneLayerUUID]
                        dprint("  PL SKINRef: ", thisLayerName, "#", skinRefs[boneLayerUUID],
                            dump(layerBoneInfluence[thisLayerUUID], true)) -- #skinsNode - 1)

                        if (layerIsBound) then
                            local invBindMat = invBindsData[InvBoneMap[boneLayerUUID .. "#" .. parentBindID]]
                            local thisInvX, thisInvY, thisInvZ = invBindMat[13], invBindMat[14], invBindMat[15]
                            local rotZ = math.atan(invBindMat[2], invBindMat[6])
                            dprintf("  invB-L #%d:  %.4f %.4f %.4f -- %.2f°",
                                InvBoneMap[boneLayerUUID .. "#" .. parentBindID], thisInvX, thisInvY, thisInvZ,
                                math.deg(rotZ))
                        end

                        parentChilds = sceneNodes
                        parentChildsType = self.CHILDSTYPE_BONES
                    elseif layerIsWarped then -- i.e. Layer out of Rig, but still Meshed
                        dprintf("  ** Layer Meshed (no Rig): %s:%s", thisLayerName, warpLayer and warpLayer:Name())
                        if not (isSame(img.poseTrans.x) and isSame(img.poseTrans.y) and isSame(img.poseTrans.z)) then
                            -- dprint("  Meshd PoseTransXY: ", img.poseTrans.x, img.poseTrans.y, img.poseTrans.z)
                        end
                        parentChilds = sceneNodes
                        parentChildsType = self.CHILDSTYPE_SCENE
                    else
                        dprint("  ** Layer unRigged/unMeshed: ", thisLayerName)
                        -- #540907
                        -- note: SetPTrans are ignored for un Rigged / un Meshed, but implemenetd here in glTF Transforms

                        local poseTrans = img.poseTrans -- img.poseTrans already /2
                        poseTrans.x = thisOrigin.x / 2 + thisOffset.x / 2 + img.poseTrans.x
                        poseTrans.y = thisOrigin.y / 2 + thisOffset.y / 2 + img.poseTrans.y

                        if not (isSame(poseTrans.x) and isSame(poseTrans.y) and isSame(poseTrans.z)) then -- close compare to 0 #03.31 +Z
                            dprint("  UnMesh @PoseTransXYZ: ", poseTrans.x, poseTrans.y, poseTrans.z)
                            nodeNode.translation = { poseTrans.x, poseTrans.y, -poseTrans.z }
                            -- img.poseTrans = poseTrans --#550802
                        end

                        -- local poseRotate = {
                        --     x = thisLayer.fRotationX:GetValue(frame00),
                        --     y = thisLayer.fRotationY:GetValue(frame00),
                        --     z = thisLayer.fRotationZ:GetValue(frame00)
                        -- }
                        local poseQuat = GetQuaternion(poseRotate.x, poseRotate.y, poseRotate.z)
                        if not (isSame(poseQuat.x) and isSame(poseQuat.y) and isSame(poseQuat.z) and
                                isSame(poseQuat.w, 1)) then
                            nodeNode.rotation = { poseQuat.x, poseQuat.y, poseQuat.z, poseQuat.w }
                        end

                        -- #550317
                        local poseScale = thisLayer.fScale:GetValue(frame00)
                        if not (isSame(poseScale.x, 1) and isSame(poseScale.y, 1) and isSame(poseScale.z, 1)) then
                            nodeNode.scale = { poseScale.x, poseScale.y, poseScale.z }
                        end

                        parentChilds = params.parent_node or sceneNodes
                        parentChildsType = self.CHILDSTYPE_GROUP
                    end
                end

                table.insert(parentChilds, #nodesNode)
                parentChildsID = #parentChilds
                table.insert(nodesNode, nodeNode)

                -- Process Layer Animation
                -----------------------------------------------
                if (not layerIsRigged) or (layerIsBound and not doSkinned) then -- Ignore Layer Animation on layers with Skinned Mesh (todo more checks)
                    -- loop Takes
                    for _, takeName in ipairs(takeNames) do
                        local isMainline = takeName == self.DEFAULT_TAKE
                        if (not self.doFBF) then
                            PrepSortedFrames(layerKeyedFrames, layerKeyedFramesSorted, takeName, thisLayerUUID,
                                isMainline)
                        end
                        ProcessLayerTranslation(thisLayer, {
                            takeName = takeName,
                            layerName = thisName,
                            pose = img,
                            trans_type = self.TRANSTYPE_LAYER,
                            is_bound = layerIsBound -- #550402 was layerIsRigged, issue with kuk_QT anim positions
                        })

                        ProcessLayerRotation(thisLayer, {
                            takeName = takeName,
                            layerName = thisLayerName,
                            trans_type = self.TRANSTYPE_LAYE,
                            rotZ = img.invR or 0,
                            is_bound = layerIsBound,
                            is_skinned = layerIsSkinned or false
                        })

                        ProcessLayerScale(thisLayer, {
                            takeName = takeName,
                            layerName = thisName,
                            trans_type = self.TRANSTYPE_LAYER
                        })

                        if (layerIsBound) then
                            -- dprintf("  👀 Vis Inherit NonRig Layer: %s @ %s -- pt[%s] / ct[%s]", thisName, takeName, parentTypeStr, childsTypeStr)
                            -- dprint("  LayerVisible: ", thisLayerName, dump(layerVisible[takeName][thisLayerUUID]))
                            -- dprint("  *FauxVisible: ", thisLayerName, dump(layerFauxVisible[takeName][thisLayerUUID]))
                            TableCopyDict(layerFauxVisible[takeName][thisLayerUUID],
                                layerVisible[takeName][thisLayerUUID]) -- #550714 Faux over

                            if (not self.doFBF) and layerVisibleFrames[takeName] and
                                layerVisible[takeName][thisLayerUUID] then
                                layerVisibleFrames[takeName][thisLayerUUID] = {} -- reset
                                for when, _ in pairs(layerVisible[takeName][thisLayerUUID]) do
                                    layerVisibleFrames[takeName][thisLayerUUID][when] = true
                                end
                                -- PrepSortedFrames(layerVisibleFrames, layerVisibleFramesSorted, takeName, thisLayerUUID, isMainline)
                            end
                        else
                            -- dprintf("  👀 Vis NonRig Layer: %s @ %s -- pt[%s] / ct[%s]", thisName, takeName, parentTypeStr, childsTypeStr)
                        end

                        ProcessLayerVisible(thisLayer, takeName, {
                            layerName = thisName,
                            trans_type = self.TRANSTYPE_LAYER,
                            parentChilds = parentChilds,
                            parentChildsID = parentChildsID,
                            parentChildsType = parentChildsType
                        })

                        -- print("  Process Layer: %s ->> %s", thisLayerName, ts(takeName))
                    end
                    -- dprint("#ghosts NodeNB: ", #ghostsNode, dump(ghostsNode))
                else
                    -- Rigged & Skinned
                    for _, takeName in ipairs(takeNames) do
                        -- If Rigged and descendant of Switch Layer, then need to inherit Switch Visibility
                        -- dprintf("  👀 Vis Rigged Layer: %s @ %s -- pt[%s] / ct[%s]", thisName, takeName, parentTypeStr, childsTypeStr)
                        -- dprint("  LayerVisible: ", thisLayerName, dump(layerVisible[takeName][thisLayerUUID]))
                        -- dprint("  *FauxVisible: ", thisLayerName, dump(layerFauxVisible[takeName][thisLayerUUID]))
                        TableCopyDict(layerFauxVisible[takeName][thisLayerUUID], layerVisible[takeName][thisLayerUUID]) -- #550714 Faux over

                        if (not self.doFBF) and layerVisibleFrames[takeName] and layerVisible[takeName][thisLayerUUID] then
                            layerVisibleFrames[takeName][thisLayerUUID] = {} -- reset
                            for when, _ in pairs(layerVisible[takeName][thisLayerUUID]) do
                                layerVisibleFrames[takeName][thisLayerUUID][when] = true
                            end
                            -- PrepSortedFrames(layerVisibleFrames, layerVisibleFramesSorted, takeName, thisLayerUUID, isMainline)
                        end

                        -- PrepSortedFrames(layerVisibleFrames, layerVisibleFramesSorted, takeName, thisLayerUUID, isMainline) -- ?do FBF
                        ProcessLayerVisible(thisLayer, takeName, {
                            layerName = thisName,
                            trans_type = self.TRANSTYPE_LAYER,
                            parentChilds = parentChilds,
                            parentChildsID = parentChildsID,
                            parentChildsType = parentChildsType
                        })
                    end
                    -- dprint("#ghosts NodeBO: ", #ghostsNode, dump(ghostsNode))
                end
                -- Process Morph Targets by baking them and adding the extra info for engine integration
                if layerIsWarped then
                    local nodeId = #nodesNode - 1
                    local warpLayerUUID = warpLayer:UUID()
                    for _, takeName in ipairs(takeNames) do
                        ProcessMorphTargets(warpLayerUUID, takeName, {
                            nodeRef = nodeId
                        })
                    end
                    -- Update any Smart Bone Morphs that reference this layerUUID to use GLTF nodeId instead
                    for _, smartBoneActions in pairs(extrasNode.smartBones) do
                        for _, morphGroup in ipairs(smartBoneActions.smartBone1Morph or {}) do
                            for _, morph in ipairs(morphGroup) do
                                if morph.layerUUID == warpLayerUUID then
                                    morph.nodeId = nodeId
                                    morph.layerUUID = nil -- remove the layerUUID field
                                end
                            end
                        end

                        for _, morphGroup in ipairs(smartBoneActions.smartBone2Morph or {}) do
                            for _, morph in ipairs(morphGroup) do
                                if morph.layerUUID == warpLayerUUID then
                                    morph.nodeId = nodeId
                                    morph.layerUUID = nil -- remove the layerUUID field
                                end
                            end
                        end
                        
                    end
                end
                zOffset = zOffset + self.Z_OFFSET                
                meshCounter = meshCounter + 1
            end
        end

        -- todo: Change to lazy creation
        local function StartGroupBuffers(thisLayer)
            local boneLayer = moho:LayerAsBone(thisLayer)
            local skel = boneLayer and boneLayer:Skeleton()
            local boneCount = skel and skel:CountBones() or 0
            if boneCount > 0 then
                -- Set all arrays for each bone in each take
                -- todo: This might be better done when processing the bones
                for _, takeName in ipairs(takeNames) do
                    bonesHasTrans[takeName] = bonesHasTrans[takeName] or {}
                    for iBone = 0, boneCount - 1 do
                        bonesHasTrans[takeName][thisLayer:UUID() .. "#" .. iBone] = {}
                    end
                end
                -- gather bone dynam state
                -- todo: This logic seems stupid reevaluate it
                if allowDynamics and not doDynamics then
                    for iBone = 0, boneCount - 1 do
                        local bone = skel:Bone(iBone)
                        if not doDynamics then
                            doDynamics = bone:AreDynamicsActive()
                        end
                        if doDynamics then
                            break
                        end
                    end
                end
            end
            for j = thisLayer:CountLayers() - 1, 0, -1 do
                local childLayer = thisLayer:Layer(j)
                local childAsGroup = moho:LayerAsGroup(childLayer)
                if childAsGroup then
                    StartGroupBuffers(childAsGroup)
                end
            end
        end

        local PreProcessAllLayers -- forward declaration

        local function PreProcessGroup(thisLayer, params)
            local noBones = HasUserTag(thisLayer, "gltf_nobones", params.no_bones)
            local noMesh = HasUserTag(thisLayer, "gltf_nomesh", params.no_mesh)
            local noWarp = HasUserTag(thisLayer, "gltf_nowarp", params.no_warp)

            -- Bone Layer Group?
            local boneLayer = moho:LayerAsBone(thisLayer)
            local skel = boneLayer and boneLayer:Skeleton()
            local boneCount = skel and skel:CountBones() or 0
            local isBoneLayer = boneCount > 0

            -- Do Prep
            local thisLayerUUID = thisLayer:UUID()

            if (thisLayer:LayerType() == MOHO.LT_SWITCH) then
                -- Enable Switch sub-layers and process
                layerByUUID[thisLayerUUID] = thisLayer
                local switchLayer = moho:LayerAsSwitch(thisLayer)
                local currentSwitch = switchLayer:GetValue(frame00)
                for j = switchLayer:CountLayers() - 1, 0, -1 do
                    local switchedLayer = switchLayer:Layer(j)
                    layerByUUID[switchedLayer:UUID()] = switchedLayer
                    moho:LayerAsSwitch(switchLayer) -- #04.23 Process All Layers uses LayerAsBone (@Crustacea\Midge)
                    -- dprintf_("  Switched Layer: [%s]:[%s] @%d %s", switchLayer:Name(), switchedLayer:Name(), moho.frame, switchLayer)
                    switchLayer:SetValue(frame00, switchedLayer:Name())
                    params.parent_type = isBoneLayer and self.PARENTTYPE_BONES or
                        self.PARENTTYPE_SWITCH -- may get changed inside P.A.L
                    -- layerAncestorType[switchedLayer:UUID()] = self.PARENTTYPE_SWITCH .. now in GetAllVis
                    PreProcessAllLayers(switchedLayer, params)
                end
                moho:LayerAsSwitch(switchLayer):SetValue(frame00, currentSwitch)
            else
                local cparams = TableCopyDict(params)
                cparams.no_bones = noBones
                cparams.no_mesh = noMesh
                cparams.no_warp = noWarp
                cparams.parent_type = self.PARENTTYPE_GROUP
                for j = thisLayer:CountLayers() - 1, 0, -1 do
                    PreProcessAllLayers(thisLayer:Layer(j), cparams)
                end
            end
        end

        local ProcessAllLayers -- forward declaration

        local function ProcessGroup(thisLayer, params)
            dprint("-- Process Group: ", thisLayer:Name())

            local thisName = "G|" .. GetUniqueLayerName(thisLayer, "_")
            local thisLayername = thisLayer:Name()
            local isBlend = HasUserTag(thisLayer, "gltf_blend", params.is_blend)
            local noMesh = HasUserTag(thisLayer, "gltf_nomesh", params.no_mesh)
            local noWarp = HasUserTag(thisLayer, "gltf_nowarp", params.no_warp)
            local doSkinned = HasUserTag(thisLayer, "gltf_skinned", params.do_skinned)

            -- Bone Layer Group?
            local boneLayer = moho:LayerAsBone(thisLayer)
            local skel = boneLayer and boneLayer:Skeleton()
            local boneCount = skel and skel:CountBones() or 0
            local isBoneLayer = boneCount > 0
            local boneLayerUUID = thisLayer:UUID()
            -- local vitGroupCount     = skel and skel:CountGroups() or 0
            -- local isVitGroup  =  vitGroupCount > 0
            local isSwitchLayer = thisLayer:LayerType() == MOHO.LT_SWITCH
            local thisOrigin = thisLayer:Origin()
            local thisOffset = params.offset or {
                x = 0,
                y = 0
            }

            -- Get values if not prepping
            local childsNode = {}
            local boneNodes = {}

            -- Bone Controlled Group?
            local parentBoneLayer, parentSkel, parentBoneCount, parentIsBoned, parentBindID, groupIsBound
            local groupBind = (not isBoneLayer) and params.group_bind
            if groupBind then
                -- Inherit Bindings
                parentBoneLayer = groupBind.layer
                parentSkel = groupBind.skel
                parentBoneCount = groupBind.count
                parentIsBoned = true
                parentBindID = groupBind.id
                groupIsBound = true
            else
                -- Gather
                parentBoneLayer = thisLayer:ControllingBoneLayer()
                parentSkel = thisLayer:ControllingSkeleton()
                parentBoneCount = parentSkel and parentSkel:CountBones() or 0
                parentIsBoned = parentBoneCount > 0
                parentBindID = parentIsBoned and ti(thisLayer:LayerParentBone()) or -1
                parentBindID = parentBindID < parentBoneCount and parentBindID or -1
                groupIsBound = parentBindID > -1 -- This Group is Layer Bound
                groupBind = groupIsBound and {
                    id = parentBindID,
                    layer = parentBoneLayer,
                    skel = parentSkel,
                    uuid = parentBoneLayer:UUID(),
                    count = parentBoneCount
                }
            end
            local parentBoneLayerUUID = parentBoneLayer and parentBoneLayer:UUID()

            -- Process sub layers in normal Group (not functional Bone layer Group)
            if not isBoneLayer then
                for j = thisLayer:CountLayers() - 1, 0, -1 do
                    ProcessAllLayers(thisLayer:Layer(j), {
                        parent_node = childsNode,
                        parent_type = isSwitchLayer and self.PARENTTYPE_SWITCH or self.PARENTTYPE_GROUP,
                        is_blend = isBlend,
                        do_skinned = doSkinned,
                        no_mesh = noMesh,
                        no_warp = noWarp,
                        offset = {
                            x = -thisOrigin.x,
                            y = -thisOrigin.y
                        },
                        group_bind = groupBind
                    })
                end
            else
                -- Functional Bone layer Group: Child content layers will be parented to Joints by Weights (not Group)
                jointNodeMap[boneLayerUUID] = {}
                table.insert(skinsNode, boneLayerUUID)
                skinRefs[boneLayerUUID] = #skinsNode - 1
                -- dprint("  PG SKINRef+: ", thisLayer:Name(),"#",skinRefs[boneLayerUUID],  dump(layerBoneInfluence[boneLayerUUID], true)) -- #skinsNode - 1)
            end

            if (#childsNode ~= 0) or isBoneLayer then -- else abort group as nowt created inside?
                local parentChilds, parentChildsID = {}, -1
                local nodeNode = {
                    [ndx("name")] = thisName, -- ("%s-%s"):format(doc, thisName)
                    children = childsNode
                }

                -- #550728 use matrix to combine global (ABS) and local transforms
                local mGlb = LM.Matrix:new_local()
                local mLcl = LM.Matrix:new_local()

                local thisInvX, thisInvY, thisInvZ = 0, 0, 0
                if groupIsBound then -- Layer single bone binded
                    -- dprint("  Parent Bound: ", thisLayer:Name(), " @ ", parentBoneLayer:Name(), " - ", parentBoneLayerUUID)
                    local jointRef = boneJointMap[parentBoneLayerUUID .. "#" .. parentBindID] + 1
                    local nodeRef = jointNodeMap[parentBoneLayerUUID][jointRef] + 1
                    local dataRef = InvBoneMap[parentBoneLayerUUID .. "#" .. parentBindID]
                    -- dprintf("GParent Ref Joint: %d  >  Node: %d", jointRef, nodeRef)
                    nodesNode[nodeRef].children = nodesNode[nodeRef].children or {} -- late
                    table.insert(nodesNode[nodeRef].children, #nodesNode)           -- boneNode
                    -- print("nodeRef:: ", dump(nodesNode[nodeRef].trans lation))
                    parentChilds = nodesNode[nodeRef].children

                    -- #550724 incl Rotation
                    -- thisInvX, thisInvY, thisInvZ = -invBindABS.x / 2, -invBindABS.y / 2, 0 -- invBindMat[13], invBindMat[14], invBindMat[15] -- 4x4 matrix
                    local invBindMat = invBindsData[dataRef]
                    thisInvX, thisInvY, thisInvZ = invBindMat[13], invBindMat[14], 0 -- 4x4 matrix (raw unrotated)
                    if not (isSame(thisInvX) and isSame(thisInvY)) then              -- #550325 from Layer
                        mGlb:Translate(thisInvX, thisInvY, thisInvZ)
                    end

                    local invBindABS = invBindsABSData[dataRef]
                    local rotZ = invBindABS.r
                    -- dprintf_("  Pose1BInvRA: %.2f°", math.deg(rotZ))
                    if not isSame(rotZ) then
                        -- local poseQuat    = GetQuaternion(0, 0, -rotZ)
                        -- nodeNode.rotation = { poseQuat.x, poseQuat.y, poseQuat.z, poseQuat.w } -- simulate Inverse Bone Matrix Rotation
                        mGlb:Rotate(LM.Z_AXIS, -rotZ)
                    end

                    dprintf("  invB-G #%d:  %.4f %.4f %.4f -- %.2f°", dataRef, thisInvX, thisInvY, thisInvZ,
                        math.deg(-rotZ))
                else
                    parentChilds = params.parent_node or sceneNodes
                    table.insert(parentChilds, #nodesNode) -- ref
                end

                local poseTrans = {
                    x = 0,
                    y = 0,
                    z = 0
                }
                local layerNodeRef = #nodesNode
                -- table.insert(parentChilds, #nodesNode) --#550710
                parentChildsID = #parentChilds
                table.insert(nodesNode, nodeNode) -- actual node

                local thisLayerUUID = thisLayer:UUID()
                -- For Unrigged Groups
                local flipH, flipV
                if (not parentIsBoned) then
                    if layerHFlip[self.DEFAULT_TAKE] and layerHFlip[self.DEFAULT_TAKE][thisLayerUUID] and
                        layerHFlip[self.DEFAULT_TAKE][thisLayerUUID][zero10M] then
                        -- dprint_("  GHFlip00: ", thisLayer:Name())
                        flipH = true
                    end
                    if layerVFlip[self.DEFAULT_TAKE] and layerVFlip[self.DEFAULT_TAKE][thisLayerUUID] and
                        layerVFlip[self.DEFAULT_TAKE][thisLayerUUID][zero10M] then
                        -- dprint_("  GVFlip00: ", thisLayer:Name())
                        flipV = true
                    end
                end

                -- #550325
                local poseScale = thisLayer.fScale:GetValue(frame00)
                if not (isSame(poseScale.x, 1) and isSame(poseScale.y, 1) and isSame(poseScale.z, 1)) or flipH or flipV then
                    if flipH then
                        poseScale.x = -poseScale.x
                    end
                    if flipV then
                        poseScale.y = -poseScale.y
                    end
                    nodeNode.scale = { poseScale.x, poseScale.y, poseScale.z }
                end

                local pose = {
                    llx = thisLayer.fTranslation:GetValue(frame00).x, -- todo#550325 frame00?
                    lly = thisLayer.fTranslation:GetValue(frame00).y,
                    llz = thisLayer.fTranslation:GetValue(frame00).z,
                    offx = thisOrigin.x + thisOffset.x,
                    offy = thisOrigin.y + thisOffset.y,
                    invX = 0,
                    invY = 0,
                    invZ = 0,
                    poseTrans = poseTrans
                }

                -- #550319
                local poseTransX, poseTransY = (pose.llx + pose.offx) / 2, (pose.lly + pose.offy) / 2
                if not (isSame(poseTransX) and isSame(poseTransY) and isSame(pose.llz)) then -- #03.31 +Z
                    poseTrans.x, poseTrans.y, poseTrans.z = poseTransX, poseTransY, pose.llz / 2
                    -- dprint("  G-PoseXY-L: ", poseTransX, poseTransY)
                    mLcl:Translate(poseTransX, poseTransY, poseTrans.z)
                end

                -- #550325
                local poseRotate = {
                    x = thisLayer.fRotationX:GetValue(frame00),
                    y = thisLayer.fRotationY:GetValue(frame00),
                    z = thisLayer.fRotationZ:GetValue(frame00)
                }
                if not isSame(poseRotate.x) then
                    mLcl:Rotate(LM.X_AXIS, poseRotate.x)
                end
                if not isSame(poseRotate.y) then
                    mLcl:Rotate(LM.Y_AXIS, poseRotate.y)
                end
                if not isSame(poseRotate.z) then
                    mLcl:Rotate(LM.Z_AXIS, poseRotate.z)
                end

                mGlb:Multiply(mLcl) -- Combine Global and Local Transforms

                local thisTrans = mGlb:GetTranslation()
                if not (isSame(thisTrans.x) and isSame(thisTrans.y) and isSame(thisTrans.z)) then
                    -- dprintf("  PoseGTransXYZ: %.4f %.4f %.4f", thisTrans.x, thisTrans.y, thisTrans.z)
                    nodeNode.translation = { thisTrans.x, thisTrans.y, -thisTrans.z } -- #550324   .. why -Z?
                end

                local thisRotZ = mGlb:GetZRotation()
                local thisQuat = GetQuaternion(poseRotate.x, poseRotate.y, thisRotZ)
                if not (isSame(thisQuat.x) and isSame(thisQuat.y) and isSame(thisQuat.z) and isSame(thisQuat.w, 1)) then
                    -- dprintf("  PoseGRotXYZ: %.2f° %.2f° %.2f°", math.deg(poseRotate.x), math.deg(poseRotate.y), math.deg(thisRotZ))
                    nodeNode.rotation = { thisQuat.x, thisQuat.y, thisQuat.z, thisQuat.w }
                end

                if isBoneLayer then -- this Bone Layer
                    -- gather bone data
                    for iBone = 0, boneCount - 1 do
                        local bone = skel:Bone(iBone)
                        local boneNode = {}
                        table.insert(boneNodes, boneNode)
                        boneNode.bone = bone
                        boneNode.id = iBone
                        boneNode.name = bone:Name()
                        boneNode.thisName = GetUniqueNodeName("B|" .. boneNode.name)
                        boneNode.parentID = bone.fParent + 1
                        boneNode.has_parent = bone.fParent > -1
                        boneNode.is_done = false
                        boneNode.is_target = skel:IsBoneATarget(iBone, frame00)
                        boneNode.childCount = 0
                        boneNode.childs = {}
                        boneNode.scaleMode = bone.fScalingMode
                        boneNode.scaled = {}
                        boneNode.is_select = bone.fSelected
                        boneNode.is_uniform = bone:IsZeroLength() or boneNode.scaleMode == self.STRETCH_UNIFORM
                        boneNode.is_pinned = bonesScaled[boneLayerUUID][iBone].is_pinned
                        boneNode.is_named = not boneNode.name:find("^B%d+[%d_ ]*$")
                        if (boneNode.is_named and thisLayer:IsSmartBoneAction(boneNode.name)) then -- Skip SmartBones todo ' 2'
                            boneNode.is_smart = true
                        end
                    end

                    -- Flag bone childs
                    for _, boneNode in ipairs(boneNodes) do
                        if (boneNode.has_parent) then
                            local parentNode = boneNodes[boneNode.parentID]
                            parentNode.has_childs = true
                            parentNode.childCount = parentNode.childCount + 1 -- but indexed elements when?
                            parentNode.is_smartb = false
                            parentNode.is_target = false
                            table.insert(parentNode.childs, boneNode) -- add to parent childs
                            boneNode.parentNode = boneNodes[boneNode.parentID]
                        end
                    end

                    -- Process Bones: Define glTF structure
                    local function ProcessBone(boneNode, params)
                        if (not boneNode.is_done) then
                            local bone = boneNode.bone
                            -- dprint("  Process Bone BN: ", bone:Name())
                            -- dprint("Processing: #< - ", iBone, " : ", boneNode.name, " : ", bone:Name())
                            if (boneNode.has_parent) then
                                -- boneNode.parentNode = boneNodes[boneNode.parentID]
                                if (not boneNode.parentNode.is_done) then -- and (not boneNode.is_smart)
                                    ProcessBone(boneNode.parentNode, {
                                        parent_node = params.parent_node
                                    })
                                end

                                -- printf("    Bone: %s -> %s", boneNode.name, boneNode.parentNode.name)
                                boneNode.parentNode.childsNode = boneNode.parentNode.childsNode or {}
                                table.insert(boneNode.parentNode.childsNode, #nodesNode)
                            else
                                table.insert(params.parent_node or sceneNodes, #nodesNode)
                            end

                            local bonesNode = {
                                [ndx("name")] = boneNode.thisName
                                -- translation = { poseT.x / 2, poseT.y / 2, 0.0 } -- local
                            }

                            -- anti-Scale #550810
                            if boneNode.is_pinned then
                                local antiSNode = {
                                    [ndx("name")] = "~" .. boneNode.thisName,
                                    children = { #nodesNode + 1 }
                                }
                                table.insert(nodesNode, antiSNode)    -- Anti Scale Node
                                boneNode.transNode = antiSNode
                                boneNode.antiNodeRef = #nodesNode - 1 -- glTF node ref for Translate/anti-Scale
                            else
                                boneNode.transNode = bonesNode
                                boneNode.antiNodeRef = #nodesNode -- glTF node ref for Translate
                            end

                            boneNode.nodeRef = #nodesNode -- glTF node ref
                            table.insert(jointNodeMap[boneLayerUUID], #nodesNode)

                            local poseFrame = zero10M            -- was startFrame
                            local poseT = LM.Vector2:new_local() -- bone.fAnimPos.value -- value not used.
                            -- ddump(boneTranslate[self.DEFAULT_TAKE])
                            if (boneTranslate[self.DEFAULT_TAKE][boneLayerUUID]) then
                                poseT.x = boneTranslate[self.DEFAULT_TAKE][boneLayerUUID][boneNode.id][poseFrame].x
                                poseT.y = boneTranslate[self.DEFAULT_TAKE][boneLayerUUID][boneNode.id][poseFrame].y
                                -- dprint_("  pre BonePoseT#: ", boneNode.name, " > ", poseT.x, poseT.y)
                            else
                                poseT.x, poseT.y = 0, 0
                                -- dprint_("  pre BonePoseT0: ", boneNode.name, " > ", poseT.x, poseT.y)
                            end

                            -- #550802 origin
                            if not boneNode.has_parent then
                                poseT.x = poseT.x - thisOrigin.x -- + -thisOffset.x
                                poseT.y = poseT.y - thisOrigin.y -- + -thisOffset.y
                            end

                            -- todo (as above - fetch from gathered bone Transforms)
                            boneNode.poseR = bone.fAnimAngle:GetValue(frame00)

                            local bonePos = LM.Vector2:new_local()
                            local boneTip = LM.Vector2:new_local()
                            bonePos:Set(0, 0)
                            boneTip:Set(1, 0)
                            bone.fRestMatrix:Transform(bonePos)
                            bone.fRestMatrix:Transform(boneTip)
                            boneNode.poseABS = {
                                x = bonePos.x,
                                y = bonePos.y,
                                r = math.atan(boneTip.y - bonePos.y, boneTip.x - bonePos.x)
                            }
                            -- dprintf_("  BonePoseR: %s > %.2f° (%.2f°) -- %d", boneNode.name, math.deg(boneNode.poseR), math.deg(boneNode.poseABS.r), frame00)
                            -- if (not boneNode.has_parent) then
                            --     boneNode.poseR = boneNode.poseR + math.pi / 2 -- (no parent)
                            -- end

                            boneNode.poseS = bone.fAnimScale:GetValue(frame00)
                            boneNode.poseTABS = LM.Vector2:new_local() -- Trans ABS
                            boneNode.poseTABS:Set(poseT)
                            if (boneNode.has_parent) then              -- make relative in global space
                                -- poseT = poseT - boneNode.parentNode.poseTABS --#550724 out
                            end
                            -- dprintf("  fnl BonePoseT0: %s > %.4f, %.4f A(%.4f, %.4f) - %.2f° A(%.2f°)", boneNode.name, poseT.x / 2, poseT.y / 2,
                            --     boneNode.poseABS.x / 2, boneNode.poseABS.y / 2, math.deg(boneNode.poseR), math.deg(boneNode.poseABS.r))

                            local poseTX = poseT.x / 2
                            local poseTY = poseT.y / 2
                            -- dprintf_("  BonePoseT0: %s > %.4f, %.4f A(%.4f, %.4f) - %.2f° A(%.2f°)", boneNode.name, poseTX, poseTY,
                            --     boneNode.poseABS.x / 2, boneNode.poseABS.y / 2, math.deg(boneNode.poseR), math.deg(boneNode.poseABS.r))
                            if not (isSame(poseTX) and isSame(poseTY)) then
                                -- if (boneNode.is_pinned) then
                                --     dprintf_("..anti")
                                -- else
                                --     dprintf_("..norm")
                                -- end
                                boneNode.transNode.translation = { poseTX, poseTY, 0.0 } -- Bone Node
                            end

                            -- #550723 Set Bone Pose Rotation (if non 0)
                            if (not isSame(boneNode.poseR)) then
                                local bonePoseQuat = GetQuaternion(0, 0, boneNode.poseR)
                                bonesNode.rotation = { bonePoseQuat.x, bonePoseQuat.y, bonePoseQuat.z, bonePoseQuat.w }
                            end

                            local rotZ = -boneNode.poseABS.r
                            if not isSame(rotZ) then -- Rotate boneNode pose ABS
                                boneNode.poseABS.x, boneNode.poseABS.y =
                                    boneNode.poseABS.x * math.cos(rotZ) - boneNode.poseABS.y * math.sin(rotZ),
                                    boneNode.poseABS.x * math.sin(rotZ) + boneNode.poseABS.y * math.cos(rotZ)
                            end

                            -- InvBindMatrix (invere Bone Pose) __ Bones 2D (Mat4)
                            -- Iden: {1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1}

                            -- NOT Row Major
                            -- [Sx*Cosθ  Sy*-Sinθ  0   Tx]
                            -- [Sx*Sinθ  Sy*Cosθ   0   Ty]
                            -- [   0        0      0   Tz]
                            -- [   0        0      0    1]

                            -- glTF is Column Major
                            -- [Sx*Cosθ   Sx*Sinθ  0    0] -- 2D in 3D
                            -- [Sy*-Sinθ  Sy*Cosθ  0    0]
                            -- [   0        0      0    0]
                            -- [   Tx       Ty     Tz   1]

                            -- local Tx, Ty, Tz = -poseT.x / 2, -poseT.y / 2, 0
                            -- local Tx, Ty, Tz = -boneNode.poseTABS.x / 2, -boneNode.poseTABS.y / 2, 0
                            local Tx, Ty, Tz = -boneNode.poseABS.x / 2, -boneNode.poseABS.y / 2, 0
                            local Sx, Sy, Sz = 1, 1, 1
                            local rRz = -boneNode.poseABS.r % PIx2 -- #540724
                            local cosRz, sinRz = math.cos(rRz), math.sin(rRz)
                            local mat4 = { Sx * cosRz, Sx * sinRz, 0, 0, Sy * -sinRz, Sy * cosRz, 0, 0, 0, 0, Sz, 0, Tx,
                                Ty, Tz, 1 }                                 -- 4x4 lazy packing Col major
                            table.insert(invBindsData, mat4)
                            table.insert(invBindsABSData, boneNode.poseABS) -- % PIx2)

                            table.insert(nodesNode, bonesNode)
                            if (boneNode.has_childs) then                     -- Moho boneNode
                                bonesNode.children = bonesNode.children or {} -- glTF bonesNode
                                boneNode.childsNode = bonesNode.children
                            end

                            -- dprint(" BoneNodeMapp: ", thisLayer:Name(), " > ",
                            --     thisLayerUUID:sub(1, 12) .. "#" .. boneNode.id .. " [" .. (#jointNodeMap[boneLayerUUID] - 1) .. "]" .. ", " .. #nodesNode - 1)
                            boneJointMap[thisLayerUUID .. "#" .. boneNode.id] = (#jointNodeMap[boneLayerUUID] - 1) -- #SC540908
                            InvBoneMap[thisLayerUUID .. "#" .. boneNode.id] = #invBindsData
                            boneNameMap[thisLayerUUID .. "#" .. boneNode.id] = boneNode.thisName
                            boneNode.is_done = true
                        end
                    end

                    for _, boneNode in ipairs(boneNodes) do
                        if doTargets or not (boneNode.is_target and not boneNode.has_childs) then -- and (not boneNode.is_smart) then
                            ProcessBone(boneNode, {
                                parent_node = childsNode
                            })
                        end
                    end
                end

                -- Gather group / bone animation data
                for _, takeName in ipairs(takeNames) do
                    local isMainline = takeName == self.DEFAULT_TAKE
                    if not self.doFBF then
                        PrepSortedFrames(layerKeyedFrames, layerKeyedFramesSorted, takeName, thisLayerUUID, isMainline)
                        -- PrepSortedFrames(layerVisibleFrames, layerVisibleFramesSorted, takeName, thisLayerUUID, isMainline) -- ?do FBF
                    end

                    ProcessLayerTranslation(thisLayer, {
                        takeName = takeName,
                        layerName = thisName,
                        layerNodeRef = layerNodeRef,
                        pose = pose,
                        trans_type = self.TRANSTYPE_LAYER,
                        is_bound = groupIsBound -- #550402
                    })

                    ProcessLayerRotation(thisLayer, {
                        takeName = takeName,
                        layerName = thisLayername,
                        layerNodeRef = layerNodeRef,
                        trans_type = self.TRANSTYPE_LAYER,
                        rotZ = 0,
                        is_bound = false,
                        is_skinned = false
                    })

                    ProcessLayerScale(thisLayer, {
                        takeName = takeName,
                        layerName = thisName,
                        layerNodeRef = layerNodeRef,
                        trans_type = self.TRANSTYPE_LAYER
                    })

                    ProcessLayerVisible(thisLayer, takeName, {
                        layerName = thisName,
                        layerNodeRef = layerNodeRef,
                        trans_type = self.TRANSTYPE_LAYER,
                        parentChilds = parentChilds,
                        parentChildsID = parentChildsID
                    })

                    -- dprint("  LayerKFsortedG @ ", takeName, table.unpack(layerKeyedFramesSorted[takeName] and layerKeyedFramesSorted[takeName][thisLayerUUID] or {}))

                    -- Scan Switch (for Smart animations etc.)
                    -- if (thisLayer:LayerType() == MOHO.LT_SWITCH) and layerSmartBoned[thisLayerUUID] then

                    -- end

                    if isBoneLayer then
                        boneKeyedFramesSorted[takeName] = boneKeyedFramesSorted[takeName] or {}
                        boneKeyedFramesSorted[takeName][thisLayerUUID] = {}
                        if not self.doFBF then
                            if (boneKeyedFrames[takeName] and boneKeyedFrames[takeName][thisLayerUUID]) then
                                boneKeyedFrames[takeName][thisLayerUUID][startFrame] = true -- TODO Quick fix. ideally just once for doc.
                                if (isMainline or doStop) then
                                    boneKeyedFrames[takeName][thisLayerUUID][stopFrame] = true
                                end
                                for when, _ in pairs(boneKeyedFrames[takeName][thisLayerUUID]) do
                                    table.insert(boneKeyedFramesSorted[takeName][thisLayerUUID], when)
                                end
                                table.sort(boneKeyedFramesSorted[takeName][thisLayerUUID])
                                -- dprint("  BoneKFSorted @ ", takeName,
                                --     table.unpack(boneKeyedFramesSorted[takeName] and
                                --         boneKeyedFramesSorted[takeName][thisLayerUUID] or {}))
                            end
                        end

                        -- bone animation
                        for _, boneNode in ipairs(boneNodes) do
                            local bone = boneNode.bone
                            local animWhens = boneKeyedFramesSorted[takeName] and
                                boneKeyedFramesSorted[takeName][thisLayerUUID] or {}

                            ProcessBoneTranslation(bone, takeName, {
                                layer = thisLayer,
                                layerName = thisName,
                                boneNode = boneNode,
                                boneID = boneNode.id,
                                nodeRef = boneNode.antiNodeRef,
                                whens = animWhens,
                                trans_type = self.TRANSTYPE_BONE,
                                oriX = thisOrigin.x / 2,
                                oriY = thisOrigin.y / 2
                            })

                            ProcessBoneRotation(bone, takeName, {
                                layer = thisLayer,
                                layerName = thisName,
                                boneNode = boneNode,
                                boneID = boneNode.id,
                                nodeRef = boneNode.nodeRef,
                                whens = animWhens,
                                trans_type = self.TRANSTYPE_BONE
                            })

                            ProcessBoneEndFlip(bone, takeName, {
                                layer = thisLayer,
                                layerName = thisName,
                                boneNode = boneNode,
                                boneID = boneNode.id,
                                nodeRef = boneNode.nodeRef,
                                whens = animWhens,
                                trans_type = self.TRANSTYPE_BONE
                            })

                            ProcessBoneSideFlip(bone, takeName, {
                                layer = thisLayer,
                                layerName = thisName,
                                boneNode = boneNode,
                                boneID = boneNode.id,
                                nodeRef = boneNode.nodeRef,
                                whens = animWhens,
                                trans_type = self.TRANSTYPE_BONE
                            })

                            -- end
                        end

                        -- bone scale animation (recursive - top down)
                        for _, boneNode in ipairs(boneNodes) do
                            local animWhens = boneKeyedFramesSorted[takeName] and
                                boneKeyedFramesSorted[takeName][thisLayerUUID] or {}
                            local function ProcessBoneScales(thisBoneNode)
                                local bone = thisBoneNode.bone
                                local boneTrans = bonesHasTrans[takeName][thisLayerUUID .. "#" .. thisBoneNode.id]

                                if not (boneTrans.endFlip or boneTrans.sideFlip) then
                                    -- dprint_("  --BoneNode: " .. thisBoneNode.name)

                                    if (thisBoneNode.is_pinned) then
                                        thisBoneNode.anti_scaled = true
                                        ProcessBoneScale(bone, takeName, {
                                            layer = thisLayer,
                                            layerName = thisName,
                                            boneNode = thisBoneNode,
                                            boneID = thisBoneNode.id,
                                            nodeRef = thisBoneNode.antiNodeRef,
                                            prefix = "~",
                                            whens = animWhens,
                                            trans_type = self.TRANSTYPE_BONE
                                        })
                                    end

                                    thisBoneNode.anti_scaled = false
                                    ProcessBoneScale(bone, takeName, {
                                        layer = thisLayer,
                                        layerName = thisName,
                                        boneNode = thisBoneNode,
                                        boneID = thisBoneNode.id,
                                        nodeRef = thisBoneNode.nodeRef,
                                        whens = animWhens,
                                        trans_type = self.TRANSTYPE_BONE,
                                        hint = ""

                                    })
                                end

                                for _, childBoneNode in ipairs(thisBoneNode.childs) do
                                    ProcessBoneScales(childBoneNode)
                                end
                            end

                            if not boneNode.has_parent then
                                ProcessBoneScales(boneNode)
                            end
                        end
                    end -- takes
                end

                if isBoneLayer then
                    -- Process sub layers in group (afer bones)
                    for j = thisLayer:CountLayers() - 1, 0, -1 do
                        ProcessAllLayers(thisLayer:Layer(j), {
                            parent_node = childsNode,
                            parent_type = self.PARENTTYPE_BONES,
                            is_blend = isBlend,
                            do_skinned = doSkinned,
                            no_mesh = noMesh,
                            no_warp = noWarp,
                            offset = {
                                x = -thisOrigin.x,
                                y = -thisOrigin.y
                            },
                            group_bind = groupBind
                        })
                    end
                end
            else
                dprint(" silent layer-abort: ", thisName)
            end
        end

        function PreProcessAllLayers(layer, params)
            if (layerIsEnabled[layer:UUID()]) then
                if ((layer:LayerType() == MOHO.LT_VECTOR) or (layer:LayerType() == MOHO.LT_IMAGE) or
                        (layer:LayerType() == MOHO.LT_TEXT)) then
                    PreProcessLayer(layer, params)
                elseif (layer:IsGroupType()) then
                    local groupLayer = moho:LayerAsGroup(layer)
                    local isMasked = groupLayer:GetGroupMask() ~= MOHO.GROUP_MASK_NONE
                    local isComped = HasUserTag(groupLayer, "gltf_comp")
                    local cparams = TableCopyDict(params)

                    if (isMasked or isComped) then
                        cparams.is_masked = true
                        cparams._is_blend = HasUserTag(groupLayer, "gltf_blend") -- local
                        PreProcessLayer(groupLayer, cparams)                     -- treat Masked group as single content layer
                    else
                        local childCount = groupLayer:CountLayers()
                        cparams.parent_type = self.PARENTTYPE_GROUP
                        if (childCount > 0) then
                            PreProcessGroup(groupLayer, cparams)
                        end
                    end
                end
            end
        end

        function ProcessAllLayers(thisLayer, params)
            if (layerIsEnabled[thisLayer:UUID()]) then
                if ((thisLayer:LayerType() == MOHO.LT_VECTOR) or (thisLayer:LayerType() == MOHO.LT_IMAGE) or
                        (thisLayer:LayerType() == MOHO.LT_TEXT)) then
                    ProcessLayer(thisLayer, params)
                elseif (thisLayer:IsGroupType()) then
                    local groupLayer = moho:LayerAsGroup(thisLayer)
                    local isMasked = groupLayer:GetGroupMask() ~= MOHO.GROUP_MASK_NONE
                    local isComped = HasUserTag(groupLayer, "gltf_comp")
                    local cparams = TableCopyDict(params)

                    if (isMasked or isComped) then
                        cparams.is_masked = true
                        cparams._is_blend = HasUserTag(groupLayer, "gltf_blend") -- local
                        ProcessLayer(groupLayer, cparams)                        -- treat Masked group as single content layer
                    else
                        local childCount = groupLayer:CountLayers()
                        cparams.parent_type = self.PARENTTYPE_GROUP
                        if (childCount > 0) then
                            ProcessGroup(groupLayer, cparams)
                        end
                    end
                end
            end
        end

        -- Collect relevant exportable property transform values at current frame
        local function GetTransforms(thisLayer, takeName)
            local val = {}
            local when = moho.frame
            local layerName = thisLayer:Name()
            local layerUUID = thisLayer:UUID()
            local skel = moho:LayerAsBone(thisLayer) and moho:LayerAsBone(thisLayer):Skeleton()
            local boneCount = skel and skel:CountBones() or 0
            local vGroupCount = skel and skel:CountGroups() or 0
            local isBone = boneCount > 0
            local isVGroup = boneCount > 1 and vGroupCount > 0

            -- local parentBoneLayer = thisLayer:ControllingBoneLayer()
            local parentSkel = thisLayer:ControllingSkeleton()
            -- local parentBoneCount = parentSkel and parentSkel:CountBones() or 0
            -- local parentIsBoned   = parentBoneCount > 0
            local parentVGroupCount = parentSkel and parentSkel:CountGroups() or 0
            local parentIsVGroup = parentVGroupCount > 0

            local isStart = (when == startFrame)
            local isFrame0 = (when == frame00)
            local whendx = isFrame0 and zero10M or when + 0

            -- for _, takeName in ipairs(takeNames) do
            local isMainline = takeName == self.DEFAULT_TAKE
            local isStartStop = isStart or (when == actionsDuration[takeName]) or
                (self.doFBF and when <= actionsDuration[takeName])
            local poseName = (not isMainline) and takeName or ""

            -- dprintf_("  preGet Transforms: [%s] %s @ #%d %s", takeName, layerName, when, whendx, layerKeyedFrames[takeName]) -- and layerKeyedFrames[takeName][layerUUID] or "nil")
            if (isMainline or thisLayer:HasAction(poseName)) then
                -- dprint_("- Get Transforms Layer: ", layerName, " @ ", takeName, " - ", when)
                if (layerKeyedFrames[takeName] and layerKeyedFrames[takeName][layerUUID]) and
                    (layerKeyedFrames[takeName][layerUUID][whendx] or isStartStop or isFrame0) then
                    -- dprintf_("hasLayerKeys:: %s: %s @ %d ", layerName, takeName, when)

                    if (not thisLayer.fTranslation:IsMuted()) then
                        layerTranslate[takeName] = layerTranslate[takeName] or {}
                        layerTranslate[takeName][layerUUID] = layerTranslate[takeName][layerUUID] or
                            {} -- todo move to Prep
                        val = thisLayer.fTranslation:GetValue(when)
                        layerTranslate[takeName][layerUUID][whendx] = {
                            x = val.x,
                            y = val.y,
                            z = val.z
                        }
                    end

                    layerRotate[takeName] = layerRotate[takeName] or {}
                    layerRotate[takeName][layerUUID] = layerRotate[takeName][layerUUID] or {} -- todo move to Prep
                    layerRotate[takeName][layerUUID][whendx] = {
                        x = thisLayer.fRotationX:IsMuted() and thisLayer.fRotationX:GetValue(frame00) or
                            thisLayer.fRotationX:GetValue(when),
                        y = thisLayer.fRotationY:IsMuted() and thisLayer.fRotationY:GetValue(frame00) or
                            thisLayer.fRotationY:GetValue(when),
                        z = thisLayer.fRotationZ:IsMuted() and thisLayer.fRotationZ:GetValue(frame00) or
                            thisLayer.fRotationZ:GetValue(when)
                    }
                    -- dprint(("[gtLR] %s --> @ %d :: °%.1f "):format(layerName, whendx, math.deg(val)))

                    if (not thisLayer.fScale:IsMuted()) then
                        layerScale[takeName] = layerScale[takeName] or {}
                        layerScale[takeName][layerUUID] = layerScale[takeName][layerUUID] or {}
                        val = thisLayer.fScale:GetValue(when)
                        layerScale[takeName][layerUUID][whendx] = {
                            x = val.x,
                            y = val.y,
                            z = val.z
                        }
                    end

                    -- Only Frame00 FlipH/V (for now)
                    if not thisLayer.fFlipH:IsMuted() and (when == frame00) and thisLayer.fFlipH:GetValue(when) then
                        layerHFlip[takeName] = layerHFlip[takeName] or {}
                        layerHFlip[takeName][layerUUID] = layerHFlip[takeName][layerUUID] or {}
                        layerHFlip[takeName][layerUUID][whendx] = thisLayer.fFlipH:GetValue(when)
                        -- dprintf_("Layer HFlip: %s @ %d/%d == %s", layerName, when, whendx, layerHFlip[takeName][layerUUID][whendx])
                    end
                    if not thisLayer.fFlipV:IsMuted() and (when == frame00) and thisLayer.fFlipV:GetValue(when) then
                        layerVFlip[takeName] = layerVFlip[takeName] or {}
                        layerVFlip[takeName][layerUUID] = layerVFlip[takeName][layerUUID] or {}
                        layerVFlip[takeName][layerUUID][whendx] = thisLayer.fFlipV:GetValue(when)
                        -- dprintf_("Layer VFlip: %s @ %d/%d == %s", layerName, when, whendx, layerVFlip[takeName][layerUUID][whendx])
                    end
                end

                local function PrepLayerTransforms(thisTransforms)
                    thisTransforms[takeName] = thisTransforms[takeName] or {}
                    thisTransforms[takeName][layerUUID] = thisTransforms[takeName][layerUUID] or {}
                end

                -- Collect Switch Layer values (regardless of timeline KFs) #5407
                if (thisLayer:LayerType() == MOHO.LT_SWITCH) and layerIsEnabled[layerUUID] then
                    if (isFrame0 or isStart) then
                        PrepLayerTransforms(layerSwitch)
                    end
                    -- #5507 TOOD: Opti -> Check if Action else
                    local switchLayer = moho:LayerAsSwitch(thisLayer)
                    local switchValue = switchLayer:SwitchValues().value:Buffer()
                    layerSwitch[takeName][layerUUID][whendx] = switchValue
                    -- dprintf("[get SwLayer]: %s:%s @ %d/%d == %s", layerName, takeName, when, whendx, switchValue)
                end

                -- Get Bones
                if (isMainline and skel and (isStart or isFrame0) and isBone) or
                    ((boneKeyedFrames[takeName] and boneKeyedFrames[takeName][layerUUID]) and
                        (boneKeyedFrames[takeName][layerUUID][whendx] or isStartStop)) then
                    -- printf("hasBoneKeys:: %s: %s @ %d ", layerName, takeName, when)
                    -- dprint("--Boned Keys:: ", takeName, layerName, " @ ", when)
                    local function PrepBoneTransforms(boneTransforms, getVGroup)
                        boneTransforms[takeName] = boneTransforms[takeName] or {}
                        if (not boneTransforms[takeName][layerUUID]) then
                            boneTransforms[takeName][layerUUID] = {}
                            if (getVGroup) then
                                for iGroup = 0, vGroupCount - 1 do
                                    boneTransforms[takeName][layerUUID][iGroup] = {}
                                end
                            else
                                for iBone = 0, boneCount - 1 do
                                    boneTransforms[takeName][layerUUID][iBone] = {}
                                end
                            end
                        end
                    end

                    -- = Bone Translation / Rotation / Scale
                    if (skel and (isFrame0 or isStart) and isBone) then
                        PrepBoneTransforms(boneTranslate)
                        PrepBoneTransforms(boneRotate)
                        PrepBoneTransforms(boneScale)
                        PrepBoneTransforms(tempScale)
                        PrepBoneTransforms(boneEndFlip)
                        PrepBoneTransforms(boneSideFlip)
                        if (isVGroup) then
                            PrepBoneTransforms(boneVGroup, true) -- skip bones
                        end
                    end

                    -- ddump(boneTranslate[self.DEFAULT_TAKE])
                    for iBone = 0, boneCount - 1 do
                        local bone = skel:Bone(iBone)

                        local boneTrans = bonesHasTrans[takeName][layerUUID .. "#" .. iBone]
                        if (isFrame0) then
                            val.x, val.y = bone.fPos.x, bone.fPos.y
                        else
                            val.x, val.y = bone.fAnimPos.value.x, bone.fAnimPos.value.y
                        end

                        -- dprint(("[getBT] %s:%s --> @ %d :: [%s] %.2f, %.2f"):format(takeName, layerName, when, bone:Name(), val.x, val.y))
                        boneTranslate[takeName][layerUUID][iBone][whendx] = {
                            x = val.x,
                            y = val.y
                        }

                        -- #bug 541007 fAngle don't work when read in Actions (in ActivateAction) - OK ib UI. .value OK in Actions, but not with Target etc.
                        local angle = bone.fAngle -- (isMainline or isSoundMuted) and or bone.fAnimAngle.value
                        boneRotate[takeName][layerUUID][iBone][whendx] = angle
                        -- if bone.fSelected then
                        --     dprint(("[getBR] #%03d fAng: %03.2f° / fAAv: %03.2f° / fAAG: %03.2f° -- %s: %s [%s]"):format(when, math.deg(bone.fAngle),
                        --         math.deg(bone.fAnimAngle.value), math.deg(bone.fAnimAngle:GetValue(when)), takeName, layerName, bone:Name()))
                        -- end

                        -- bone.fAnimScale.value - (was bone.fScale --#550324) #550423 back: fScale aft tests !Show Position
                        local scale = bone.fScale
                        tempScale[takeName][layerUUID][iBone][whendx] = math.max(scale, self.MIN_BONE_SCALE)

                        -- dprint(("[getBR] %s:%s --> @ %d :%s: °%5g"):format(takeName, layerName, when, bone:Name(), ("%.2f"):format(math.deg(angle))))
                        -- dprint(("[getBS] %s:%s --> @ %d :%s: %5g%%"):format(takeName, layerName, when, bone:Name(), ("%.2f"):format(scale * 100)))

                        local flipEnd = bone.fFlipH.value
                        local flipSide = bone.fFlipV.value
                        boneEndFlip[takeName][layerUUID][iBone][whendx] = flipEnd
                        if flipEnd then
                            boneTrans.endFlip = true
                        end
                        boneSideFlip[takeName][layerUUID][iBone][whendx] = flipSide
                        if flipSide then
                            boneTrans.sideFlip = true
                        end

                        -- if (flipEnd) then  dprint_(("[getBEF] %s:%s --> @ %d :%s: %s"):format(takeName, layerName, when, bone:Name(), flipEnd)) end
                        -- if (flipSide) then  dprint_(("[getBSF] %s:%s --> @ %d :%s: %s"):format(takeName, layerName, when, bone:Name(), flipSide)) end
                    end
                    -- ddump(boneTranslate[self.DEFAULT_TAKE])
                    -- ddump(boneScale[self.DEFAULT_TAKE])

                    -- Run bones again for anti-scale (if needed). If boneParent is scaled, then child bone must be anti-scaled.
                    -- local animScale = {}
                    for iBone = 0, boneCount - 1 do
                        local bone = skel:Bone(iBone)
                        if (bone.fParent == -1) then -- top down (rooted bones)
                            local bScale_ = {
                                -- upScale = 1,
                                myScale = tempScale[takeName][layerUUID][iBone][whendx],
                                angle = 0 -- boneRotate[takeName][layerUUID][iBone][whendx]
                            }
                            boneScale[takeName][layerUUID][iBone][whendx] = bScale_
                            -- if bone.fSelected and (startedFrame == 0 or when == startedFrame) then
                            --     dprintf_("Bone_ TransScale: %s @ %d -- p: %.2f, l: %.2f, a: %.1f°", bone:Name(), when, bScale_.upScale,
                            --         bScale_.myScale, math.deg(bScale_.angle))
                            -- end

                            local function GetChildBoneScale(boneID)
                                local boneChilds = bonesChilds[layerUUID] and bonesChilds[layerUUID][boneID] or {}
                                for _, childID in ipairs(boneChilds) do
                                    -- dprintf_("Bone Child: %s @ %d -- %s", bone:Name(), when, skel:Bone(childID):Name())
                                    local childScale = tempScale[takeName][layerUUID][childID][whendx]
                                    local parentScale = boneScale[takeName][layerUUID][boneID][whendx]
                                        .myScale -- GetParentBoneScale(childBone.fParent)

                                    -- = thisScale
                                    local bScale = {
                                        -- upScale = parentScale,
                                        myScale = childScale,
                                        angle = boneRotate[takeName][layerUUID][childID][whendx]
                                    }
                                    boneScale[takeName][layerUUID][childID][whendx] = bScale

                                    -- if (bone.fSelected or parentBone.fSelected) and (startedFrame == 0 or when == startedFrame) then
                                    --     dprintf_("Bone  TransScale: %s (%.2f) >> %s (%.2f) @ %d --> (%.2f X %.2f) ==> %s (%.2f)", parentBone:Name(), parentScale,
                                    --         childBone:Name(), childScale, when, 1 / parentScale, childScale, childBone:Name(), thisScale)
                                    -- end
                                    GetChildBoneScale(childID)
                                end
                                -- end
                            end

                            GetChildBoneScale(iBone) -- run for children, and children of children ..
                        end
                    end

                    -- for iBone = 0, boneCount - 1 do
                    --     local bone = skel:Bone(iBone)

                    --     -- local antiScale = 1 / GetParentBoneScale(childBone.fParent)
                    --     -- local thisScale = animScale * antiScale

                    --     -- local animScale = tempScale[takeName][layerUUID][iBone][whendx]
                    --     -- local antiScale = 1 / GetParentBoneScale(bone.fParent)
                    --     -- local thisScale = animScale * antiScale
                    --     -- boneScale[takeName][layerUUID][iBone][whendx] = thisScale
                    --     -- dprintf_("Bone AntiScale: %s @ %d -- %.2f x [%.2f]  ==>  %03d%%", bone:Name(), when, animScale, antiScale, LM.Round(thisScale * 100))
                    -- end

                    -- Get Vitruvian Bone Group transforms (this Bone Layer)
                    if isVGroup then
                        for iGroup = 0, vGroupCount - 1 do
                            local vGroup = skel:Group(iGroup)
                            if vGroup.fEnabled and (vGroup:CountBones() > 1) then
                                local activeBone = vGroup:ActiveBone() -- M_Bone
                                boneVGroup[takeName][layerUUID][iGroup][whendx] = skel:BoneID(activeBone)
                                -- dprint(("[getVG] %s:%s --> @ %d :: [%s]:[%s]"):format(takeName, layerName, when, vGroup:Name(), activeBone:Name()))
                            end
                        end
                    end
                end
                -- dprint("- Get Transforms _DONE_: ", layerName, " @ ", takeName, " - ", when)

                -- todo Conflicts with Switched Layer (use Channels?)
                -- if (layerVisibleFrames[takeName] and layerVisibleFrames[takeName][layerUUID]) and (layerVisibleFrames[takeName][layerUUID][whendx]) then --  or isStartStop #540927
                if ((layerVisibleFrames[takeName] and layerVisibleFrames[takeName][layerUUID]) and
                        (layerVisibleFrames[takeName][layerUUID][whendx])) or isStartStop then --  #550711 Stop KF mssing on simple KF export
                    -- Get Timeline Layer Visibility
                    if (not thisLayer.fVisibility:IsMuted()) then
                        layerVisible[takeName] = layerVisible[takeName] or {}
                        layerVisible[takeName][layerUUID] = layerVisible[takeName][layerUUID] or {}
                        layerVisible[takeName][layerUUID][whendx] = thisLayer.fVisibility:GetValue(when)
                        -- dprintf_("  Get Transform: %s %s @ %s / %d => %s", layerName, layerUUID, takeName, when, thisLayer.fVisibility:GetValue(when))
                    end -- ALl KeyedFramesSorted
                end

                -- Get Vitruvianed Layer visibility (any Layer)
                if (isFrame0 or isStart) then
                    PrepLayerTransforms(vitruvianVisible)
                    PrepLayerTransforms(layerVisibleNG)
                end

                if parentIsVGroup and layerIsEnabled[layerUUID] then
                    local jCount = layerBoneInfluence[layerUUID] and #layerBoneInfluence[layerUUID] or -1
                    local isVis = false
                    for j = 1, jCount do
                        local boneID = layerBoneInfluence[layerUUID][j]
                        local bone = parentSkel:Bone(boneID)
                        if (bone:IsGroupVisible()) then
                            isVis = true
                            break
                        end
                    end
                    if (jCount > 0) then
                        vitruvianVisible[takeName][layerUUID][whendx] = isVis
                    end
                end

                -- Get Visibility NG (any Frame) #550719
                thisLayer = thisLayer ---@type MOHO.MohoLayer
                if layerIsEnabled[layerUUID] and when <= actionsDuration[takeName] then
                    layerVisibleNG[takeName][layerUUID][whendx] =
                        thisLayer:IsFullyVisible(mohodoc, true, true, -1, false, true) -- #550731 try iGprarent
                    -- dprintf_("  Get Transform: %s %s @ %s / %d => %s", layerName, layerUUID, takeName, when, isVis)
                else
                    if not layerIsEnabled[layerUUID] then
                        dprintf_("!!! Layer not enabled: %s %s @ %s / %d", layerName, layerUUID, takeName, when)
                    end -- never here?
                end

                -- if (takeCount > 1) then
                --     thisLayer:ActivateAction("")
                --     mohodoc:SetCurrentDocAction("")
                -- end -- reset active action
            end
            -- end
        end

        local function GetAllTransforms(thisLayer, takeName)
            if (layerIsEnabled[thisLayer:UUID()]) then
                if (thisLayer:LayerType() == MOHO.LT_VECTOR) or (thisLayer:LayerType() == MOHO.LT_IMAGE) or
                    (thisLayer:LayerType() == MOHO.LT_TEXT) then
                    GetTransforms(thisLayer, takeName)
                elseif (thisLayer:IsGroupType()) then
                    local groupLayer = moho:LayerAsGroup(thisLayer)
                    GetTransforms(groupLayer, takeName)
                    if (groupLayer:GetGroupMask() == MOHO.GROUP_MASK_NONE) then
                        for j = groupLayer:CountLayers() - 1, 0, -1 do
                            GetAllTransforms(groupLayer:Layer(j), takeName)
                        end
                    end
                end
            end
        end


        local function GetBoneKeyedFrames(boneLayer, takeName)
            local poseName = (takeName ~= self.DEFAULT_TAKE) and takeName or ""
            -- dprint("GGet BoneKeyedFrames: [", params.takeName, "]", boneLayer:Name())
            if (takeName == self.DEFAULT_TAKE or boneLayer:HasAction(poseName)) then
                if (takeCount > 1) then
                    boneLayer:ActivateAction(poseName)
                end -- ! would creates action if not exists
                -- dprint("Get BoneKeyedFrames: [", takeName, "]", boneLayer:Name())
                GetKeyedFrames(boneLayer, takeName, CHANNEL_BONE, CHANNEL_SWITCH, boneKeyedFrames, {
                    type = "bone"
                })
                if (takeCount > 1) then
                    boneLayer:ActivateAction("")
                end
            end
        end

        local function GetLayerKeyedFrames(thisLayer, takeName)
            local poseName = (takeName ~= self.DEFAULT_TAKE) and takeName or ""
            if (takeName == self.DEFAULT_TAKE or thisLayer:HasAction(poseName)) then
                if (takeCount > 1) then
                    thisLayer:ActivateAction(poseName)
                end -- ! would creates action if not exists
                -- dprintf_("    Get LayerKeyedFrames: %s, with pose: [%s]", thisLayer:Name(), takeName)

                -- Layer H/V Flipped (@00) - single Key
                if (takeName == self.DEFAULT_TAKE) then
                    if (not thisLayer.fFlipH:IsMuted()) and thisLayer.fFlipH:GetValue(frame00) then -- (thisLayer.fFlipH:CountKeys() > 1) and
                        GetKeyedFrames(thisLayer, takeName, CHANNEL_LAYER_FLIP_H, CHANNEL_LAYER_FLIP_H + 1, layerHFlip,
                            {
                                pose_only = true
                            })
                    end
                    if (not thisLayer.fFlipV:IsMuted()) and thisLayer.fFlipV:GetValue(frame00) then -- (thisLayer.fFlipV:CountKeys() == 1) and
                        GetKeyedFrames(thisLayer, takeName, CHANNEL_LAYER_FLIP_V, CHANNEL_LAYER_FLIP_V + 1, layerVFlip,
                            {
                                pose_only = true
                            })
                    end
                end

                GetKeyedFrames(thisLayer, takeName, CHANNEL_LAYER_T, CHANNEL_PHYSICS_NUDGE, layerKeyedFrames, {})

                -- Vis&Switch (step)
                GetKeyedFrames(thisLayer, takeName, CHANNEL_LAYER_VIS, CHANNEL_LAYER_VIS + 1, layerVisibleFrames, {
                    skip_full = true
                })

                -- Layer Switch
                if (thisLayer:LayerType() == MOHO.LT_SWITCH) then
                    GetKeyedFrames(thisLayer, takeName, CHANNEL_SWITCH, CHANNEL_SWITCH + 1, layerSwitchedFrames, {
                        is_switch = true,
                        skip_full = true
                    })
                end

                if (takeCount > 1) then
                    thisLayer:ActivateAction("")
                end
            end
        end

        -- Collect reference to all exportable items, timeline keyframes (not their values)
        local function GetAllKeyedFrames(thisLayer, takeName)
            -- dprint("parans:: ", dump(params))
            if (layerIsEnabled[thisLayer:UUID()]) then
                if (thisLayer:LayerType() == MOHO.LT_VECTOR) or (thisLayer:LayerType() == MOHO.LT_IMAGE) or
                    (thisLayer:LayerType() == MOHO.LT_TEXT) then
                    GetLayerKeyedFrames(thisLayer, takeName)
                elseif (thisLayer:IsGroupType()) then
                    GetLayerKeyedFrames(thisLayer, takeName)
                    local groupLayer = moho:LayerAsGroup(thisLayer)
                    if (groupLayer:GetGroupMask() == MOHO.GROUP_MASK_NONE) then
                        local boneLayer = moho:LayerAsBone(groupLayer)
                        local skel = boneLayer and boneLayer:Skeleton()
                        local boneCount = skel and skel:CountBones() or 0
                        if (boneCount > 0) then
                            GetBoneKeyedFrames(boneLayer, takeName)
                        end

                        for j = groupLayer:CountLayers() - 1, 0, -1 do
                            GetAllKeyedFrames(groupLayer:Layer(j), takeName)
                        end
                    end
                end
            end
        end

        -- -----------------------------------------------
        -- ================== RunRunRun ==================

        -- Determine Layer Visibility, was primarily for old PNG export, but now determines
        -- if Layer should be included for export processing, and determines available Takes.
        GetAllLayersVisibility()

        -- prep Takes data structure
        for _, takeName in ipairs(takeNames) do
            local sortName = (takeName ~= self.DEFAULT_TAKE) and takeName or "" -- ___MAINLINE
            animTakesData[takeName] = {
                [ndx("name")] = takeName,
                channels = {},
                samplers = {},
                _sort = sortName
            }
        end

        -- Start all buffers for Group Layers
        dprint("Start all Group Buffers")
        for i = moho.document:CountLayers() - 1, 0, -1 do
            local thisLayer = moho.document:Layer(i)
            local groupLayer = thisLayer:IsGroupType() and moho:LayerAsGroup(thisLayer) or nil
            if groupLayer then
                StartGroupBuffers(groupLayer)
            end
        end

        -- PreProces all layers. Generates images.
        -- todo: Fill what it does more
        dprint("PreProcess AllLayers")
        for i = moho.document:CountLayers() - 1, 0, -1 do
            PreProcessAllLayers(moho.document:Layer(i), {
                parent_type = self.PARENTTYPE_ROOT
            })
        end

        -- Gather Keyframed Frames only (no values)
        if (takeCount > 1) then
            for _, takeName in ipairs(takeNames) do
                for i = moho.document:CountLayers() - 1, 0, -1 do
                    GetAllKeyedFrames(moho.document:Layer(i), takeName)
                end
                -- dprintf("  GetT AllKeyedFrames: %s ==> max# %d", takeName, actionsDuration[takeName])
            end
            -- if (takeCount > 1) then moho.layer: ActivateAction("") end -- reset to Mainline (#550731 now inline)
        else
            for i = moho.document:CountLayers() - 1, 0, -1 do
                GetAllKeyedFrames(moho.document:Layer(i), self.DEFAULT_TAKE)
            end
            -- dprintf("  GetD AllKeyedFrames: %s ==> max# %d", self.DEFAULT_TAKE, actionsDuration[self.DEFAULT_TAKE])
        end

        -- pdump(layerKeyedFramesSorted)
        -- print("layerKeyeed: ~", dump(layerKeyedFrames))
        table.insert(allKeyedFramesSorted, frame00) -- need for Bone Pose
        if self.doFBF then
            -- Prep for FBF (Mainline)
            for i = startFrame, maxKeyedFrame, self.stepFBF do
                table.insert(allKeyedFramesSorted, i)
            end
        else
            -- non FBF, ensure we include  Start/Stop Frames
            allKeyedFrames[startFrame] = true
            allKeyedFrames[stopFrame] = true -- end (Mainline)
            for when, _ in pairs(allKeyedFrames) do
                table.insert(allKeyedFramesSorted, when)
            end
        end

        -- include 'stop' frame of Action Takes
        for _, takeName in ipairs(takeNames) do
            if (actionsDuration[takeName] > 0) then
                table.insert(allKeyedFramesSorted, actionsDuration[takeName])
            end
        end
        table.sort(allKeyedFramesSorted)

        -- deduplicate allKeyedFramesSorted
        for i = #allKeyedFramesSorted, 2, -1 do
            if (allKeyedFramesSorted[i] == allKeyedFramesSorted[i - 1]) then
                -- dprint("  Deduped: ", allKeyedFramesSorted[i], " @ ", i)
                table.remove(allKeyedFramesSorted, i) -- table.delete is not a thing?
            end
        end

        if not self.doFBF then
            dprint("allKeyedFramesSorted: #", #allKeyedFramesSorted, " -- ", table.concat(allKeyedFramesSorted, ", "))
        end

        -- Scroll through the timeline (using detected keyed frames) to get all property transform values
        -- Essentially builds an array of transform vals for all layers, bones, switches, etc. at each keyed frame
        dprint("Get AllTransforms: ...")
        local thisLayer
        local function GetActionTransforms(takeName)
            local isMainline = takeName == self.DEFAULT_TAKE
            local poseName = (not isMainline) and takeName or ""
            -- dprintf_("  -- Get AllTransforms: %s by [%s] #%d", takeName, takeLayerName, actionsDuration[takeName])
            if (takeCount > 1) then
                if (isMainline) then
                    thisLayer = moho.layer
                else
                    thisLayer = layerByUUID[takeLayer[takeName]] -- #550729 try <any> layer activate Action
                end

                mohodoc:SetCurrentDocAction(poseName)
                thisLayer:ActivateAction(poseName)
            end -- ! would create action if not exists

            for _, when in ipairs(allKeyedFramesSorted) do
                -- dprint("Get AllTransforms: ...", when, " / ", maxKeyedFrame)
                -- if (moho.frame ~= when) and not is SoundMuted then
                moho:SetCurFrame(when, true, doDynamics) -- #0514 when, UpdateUI, enableDynamicBones
                -- end
                for i = moho.document:CountLayers() - 1, 0, -1 do
                    GetAllTransforms(moho.document:Layer(i), takeName)
                end
                if when >= actionsDuration[takeName] then -- #550708  maxKeyedFrame
                    -- dprint("Get AllTransforms: ... done: ", when, " >= ", maxKeyedFrame)
                    break
                end
            end

            if (takeCount > 1) and not isMainline then
                thisLayer:ActivateAction("") -- reset active action
            end                              -- ! would create action if not exists
        end

        GetActionTransforms(self.DEFAULT_TAKE)  -- Mainline 1st
        for _, takeName in ipairs(takeNames) do -- #550729 loop takes (outer)
            local notMainline = takeName ~= self.DEFAULT_TAKE
            if notMainline then
                GetActionTransforms(takeName) -- Action Takes
            end
        end

        mohodoc:SetCurrentDocAction("")

        local function OptimizeThis(allChanValues, params)
            -- print("OptimizeThis: ", params.chanName)
            local isXYZ, isBone, isStep, isBool, isdBug = params.is_xyz, params.is_bone, params.is_step, params.is_bool,
                params.is_dbug
            isStep = isStep or isBool
            local defaultVal, delKey, keepPose, keepSame, keepStart = true, params.del_keys ~= false, params.keep_pose,
                params.keep_same, params.keep_start
            if isBool then
                defaultVal = params.default_val
            end
            local BIG_NUM = 1e+6 -- 1 mil.  was math.huge

            for takeName, takeChanVals in pairs(allChanValues) do
                for uuid, chanVals in pairs(takeChanVals) do
                    -- if (chanVals) then -- can be nil with new max KeyedFrames stuff??
                    -- if isdBug then dprintf_("OptimizeThis: %s: %s, %s >> %s", layerByUUID[uuid]:Name(), params.chanName, takeName, dump(chanVals)) end
                    local keyedFramesSorted, vals

                    -- Single Dimension values
                    -- todo: isStep and 1 state == On (only) == Key0 (no need for Ghost / Aanin)
                    local function OptiMe(keys, id)
                        local lastVal, nextVal
                        lastVal, nextVal = BIG_NUM, BIG_NUM
                        local isAllSame = true
                        local nextWhen = keys[2]
                        local isLastSame, isNextSame

                        if params.chanName == "layer Visible" then
                            keepSame = layerAncestorType[uuid] == self.PARENTTYPE_SWITCH
                            -- dprintf_("OptiMe: layer Visible - %s %s %s K/Same: %s", takeName, uuid, layerByUUID[uuid]:Name(), keepSame)
                        end

                        -- if (isdBug) then dprintf_("OptiMe: %s, %s >> %s:%s", params.chanName, takeName, dump(keys), dump(chanVals)) end

                        -- If is Stepped then keep start (if not default), and allow del of stop
                        for i, when in ipairs(keys) do
                            local whendx = (when == frame00) and zero10M or when
                            local thisVal = vals[whendx]
                            if (isBool and thisVal == nil) then
                                thisVal = defaultVal
                            end

                            if nextWhen then
                                nextVal = vals[nextWhen]
                            else
                                nextVal = BIG_NUM -- isStep and thisVal or BIG_NUM
                            end

                            if isStep then
                                isLastSame = thisVal == lastVal
                                if (isBool) then
                                    isNextSame = thisVal == (nextVal or false)
                                else
                                    isNextSame = defaultVal -- thisVal == nextVal
                                end
                            else
                                isLastSame = isSame(thisVal, lastVal)
                                isNextSame = isSame(thisVal, nextVal)
                            end

                            if (lastVal ~= BIG_NUM and not isLastSame) or (nextVal ~= BIG_NUM and not isNextSame) then
                                isAllSame = false -- Don't del all keys
                            end

                            -- if (isdBug and isStep) then
                            --     dprintf("  #%d: %s ⟪ %s ⟫ %s -- nx: (%s) ls?:%s, ns?:%s", when, lastVal, thisVal, nextVal, nextWhen, isLastSame, isNextSame)
                            -- end
                            -- #550330 - was: (isLastSame and isNextSame), but FBFBounceBall did not run to 96 frames (Switch/Visibility)
                            if ((when == frame00) and not keepPose) or
                                (delKey and ((isLastSame and isNextSame) or (isBool and isLastSame)) and (i ~= #keys) and
                                    (not isBool or (when ~= startFrame))) then -- #541008 and (i + 1 ~= #keys) then       --#540921 (when ~= stopFrame) then -- key is redundant (?keep end Frame key)
                                -- if (isdBug) then dprint("  -- Delete key: ", params.chanName, when) end                                                             -- %.1f° math.deg(thisVal)
                                vals[whendx] = nil
                            end

                            if not ((when == frame00) and not keepPose) then
                                lastVal = thisVal
                            end
                            nextWhen = keys[i + 2]
                        end

                        if isAllSame and (not keepStart) and ((keepSame == nil) or (lastVal ~= keepSame)) then
                            if (isStep and not isBool) then
                                -- dprint("  -- NOT Delete all Step keys")
                            else
                                -- dprint_("  -- Delete all keys (no animation): ", params.chanName, takeName, id)
                                if isBone then
                                    takeChanVals[uuid][id] = nil -- < remove bone subchannel / all keys
                                    -- pdump(allChanValues[uuid])
                                else
                                    takeChanVals[uuid] = {} -- < remove subchannel / all keys
                                end
                            end
                        end
                        return isAllSame
                    end

                    -- Multi Dimension values
                    local function OptiMeXYZ(keys, id)
                        local thisVal = {}
                        local lastVal, nextVal = {
                            x = BIG_NUM,
                            y = BIG_NUM,
                            z = BIG_NUM
                        }, {
                            x = BIG_NUM,
                            y = BIG_NUM,
                            z = BIG_NUM
                        }
                        local isAllSame = true
                        local nextWhen = keys[2]
                        -- local doExit = false

                        if (isdBug) then
                            dprintf_("OptiMeXYZ: %s, %s >> %s:%s", params.chanName, takeName, dump(keys), dump(vals))
                        end

                        if (#keys > 1) then
                            for i, when in ipairs(keys) do
                                local whendx = (when == frame00) and zero10M or when
                                if nextWhen then
                                    nextVal.x, nextVal.y, nextVal.z = vals[nextWhen].x, vals[nextWhen].y,
                                        vals[nextWhen].z or BIG_NUM
                                else
                                    nextVal = {
                                        x = BIG_NUM,
                                        y = BIG_NUM,
                                        z = BIG_NUM
                                    }
                                    -- doExit = true
                                end
                                thisVal.x, thisVal.y, thisVal.z = vals[whendx].x, vals[whendx].y,
                                    vals[whendx].z or BIG_NUM

                                local isLastSame = isSame(thisVal.x, lastVal.x, nil, 'x') and
                                    isSame(thisVal.y, lastVal.y, nil, 'y') and
                                    isSame(thisVal.z or BIG_NUM, lastVal.z, nil, 'z')
                                local isNextSame = isSame(thisVal.x, nextVal.x, nil, 'x') and
                                    isSame(thisVal.y, nextVal.y, nil, 'y') and
                                    isSame(thisVal.z or BIG_NUM, nextVal.z, nil, 'z')
                                if (lastVal.x ~= BIG_NUM and not isLastSame) or
                                    (nextVal.x ~= BIG_NUM and not isNextSame) then
                                    isAllSame = false -- Don't del all keys
                                end
                                if (isdBug) then
                                    dprint_(
                                        ("  # %d: %.3f, %.3f, %.3f -- wn: (%d,%s) %5g, %.5g, %5g --> l:%s, n:%s"):format(
                                            when, thisVal.x, thisVal.y, thisVal.z, when, nextWhen, nextVal.x, nextVal.y,
                                            nextVal.z, isLastSame, isNextSame))
                                end

                                if ((when == frame00) and not keepPose) or
                                    (delKey and (isLastSame and isNextSame) and (i ~= #keys)) then -- #550325 -- and (i + 1 ~= #keys)) then --(when ~= stopFrame) then -- key is redundant (?keep end Frame key)
                                    if (isdBug) then
                                        dprint_("  -- Delete XYZ key: ", params.chanName, when)
                                    end
                                    vals[whendx] = nil
                                end

                                lastVal.x, lastVal.y, lastVal.z = thisVal.x, thisVal.y, thisVal.z
                                nextWhen = keys[i + 2]
                                if (not vals[nextWhen]) then
                                    nextWhen = nil
                                end
                            end
                        else
                            isAllSame = true
                        end

                        if (isAllSame and not keepPose) then
                            -- dprint("  -- Delete XYZ all keys (no animation): ", params.chanName, takeName, id)
                            if isBone then
                                takeChanVals[uuid][id] = nil -- < remove bone subchannel / all keys
                                -- pdump(allChanValues[uuid])
                            else
                                takeChanVals[uuid] = {} -- < remove subchannel / all keys
                                -- pdump(take[uuid])
                            end
                        end
                        return isAllSame
                    end

                    local function DoOpti(id)
                        keyedFramesSorted = {}
                        for when, _ in pairs(vals) do
                            when = (when == zero10M) and frame00 or when
                            table.insert(keyedFramesSorted, when)
                        end
                        table.sort(keyedFramesSorted)
                        -- dprint("Opti this Key ", params.chanName, ": ", uuid, " # ", #keyedFramesSorted, " >> ", dump(keyedFramesSorted))
                        if isXYZ then
                            OptiMeXYZ(keyedFramesSorted, id)
                        else
                            -- dprint_("Opti Bone: ", id or "_", params.chanName)
                            OptiMe(keyedFramesSorted, id)
                        end

                        -- dprint_("  keyedFramesSorted: ", dump(keyedFramesSorted))
                    end

                    if isBone then
                        -- print(dump(chanVals))
                        for boneID, boneChanVals in pairs(chanVals) do -- iterate bones
                            vals = boneChanVals
                            DoOpti(boneID)
                        end
                    else
                        vals = chanVals
                        DoOpti()
                    end
                    -- end
                end
            end
        end

        -- Switch Special: Get Switch Transforms (using Timeline Keyframes)
        -- dprint(" SwitchLayerKFsDmp: ", dump(layerSwitchedFrames))
        -- dprint(" SwitchLayerValDmp pre: ", dump(layerSwitch))
        OptimizeThis(layerSwitch, {
            chanName = "layer Switch",
            is_xyz = false,
            is_step = true,
            is_dbug = false,
            keep_start = true
        }) -- # 550711 missing 1st key in SwitchLayerValDmp ?? keep_pose .. keep_pose = tru
        -- dprint(" SwitchLayerValDmp pst: ", dump(layerSwitch))

        -- dprint("pre vitruvianVisible: ", dump(vitruvianVisible))
        -- dprint("pre VitMerge layerVisible: ", dump(layerVisible))

        -- Merge layer and Vitruvian visibility
        local next = next
        for takeName, take in pairs(vitruvianVisible) do
            for uuid, _ in pairs(take) do
                if next(vitruvianVisible[takeName][uuid]) then -- vitruvianVisible[takeName][uuid] and
                    local thisLayeredState, thisVitruvianState = true, true
                    for when = startFrame, actionsDuration[takeName] do
                        if (layerVisible[takeName][uuid][when] ~= nil) then
                            thisLayeredState = layerVisible[takeName][uuid][when]
                        end
                        if vitruvianVisible[takeName][uuid] and (vitruvianVisible[takeName][uuid][when] ~= nil) then
                            thisVitruvianState = vitruvianVisible[takeName][uuid][when]
                        end
                        layerVisible[takeName][uuid][when] = thisLayeredState and thisVitruvianState
                    end
                    -- dprint("    VGroupVisible was: ", layerByUUID[uuid]:Name(), dump(vitruvianVisible[takeName][uuid]))
                end
            end
        end

        -- dprint("pst VitMerge layerVisible: ", dump(layerVisible))

        OptimizeThis(layerVisible, {
            chanName = "layer Visible",
            is_xyz = false,
            is_bool = true,
            keep_same = false
        }) -- # Pre optimize before adding SwitchLayer switches (esp. for FBF)
        -- dprint("ppst layerVisible: ", dump(layerVisible))

        local switchedVisible = {} -- Switched Layer visibility
        for takeName, take in pairs(layerSwitch) do
            -- dprint(" SwitchLayersTake: ", takeName, " #", takeCount, " ..> ", stopFrame)
            layerVisible[takeName] = layerVisible[takeName] or {}
            switchedVisible[takeName] = switchedVisible[takeName] or {}
            layerKeyedFrames[takeName] = layerKeyedFrames[takeName] or {}
            layerVisibleFrames[takeName] = layerVisibleFrames[takeName] or {}

            for uuid, whens in pairs(take) do
                local switchLayer = moho:LayerAsSwitch(layerByUUID[uuid])
                local defaultSwitchedLayer = switchLayer:Layer(switchLayer:CountLayers() - 1) -- last (Top) sublayer

                -- pre populate, ready for [when]
                for j = 0, switchLayer:CountLayers() - 1 do
                    local subLayer = switchLayer:Layer(j)
                    local subLayerUUID = subLayer:UUID()
                    if (layerIsEnabled[subLayerUUID]) then
                        -- dprint("   SW Layer PrePop: ", subLayer:Name(), " / ", takeName, " / ", subLayerUUID)
                        layerVisible[takeName][subLayerUUID] = layerVisible[takeName][subLayerUUID] or {}
                        switchedVisible[takeName][subLayerUUID] = switchedVisible[takeName][subLayerUUID] or {}
                        -- switchedVisible[takeName][subLayerUUID][startFrame] = false -- default for switched layers
                        layerKeyedFrames[takeName][subLayerUUID] = layerKeyedFrames[takeName][subLayerUUID] or {}
                        layerVisibleFrames[takeName][subLayerUUID] = layerVisibleFrames[takeName][subLayerUUID] or {}
                    end
                end

                -- gather sublayer states for this switch layer (KeyFramed)
                for when, switchName in pairs(whens) do
                    -- local switchName = switchChan:GetValue(when)
                    local switchedLayer = switchLayer:LayerByName(switchName) or defaultSwitchedLayer
                    for j = 0, switchLayer:CountLayers() - 1 do -- loop switched layers
                        local subLayer = switchLayer:Layer(j)
                        local subLayerUUID = subLayer:UUID()
                        if (layerIsEnabled[subLayerUUID]) then
                            -- dprint("  Set SwLayer KeyedFrames: ", subLayer:Name(), " @ ", when, " / ", takeName, " / ", subLayerUUID)
                            layerKeyedFrames[takeName][subLayerUUID][when] = true -- temp?? todo
                            layerVisibleFrames[takeName][subLayerUUID][when] = true

                            -- switchedVisible[takeName][subLayerUUID] = switchedVisible[takeName][subLayerUUID] or {} -- actual values
                            if (subLayer == switchedLayer) then
                                -- dprint("   Switched Layer:", switchedLayer:Name(), " [ON] @ ", when)
                                switchedVisible[takeName][subLayerUUID][when] = true
                            else
                                -- dprint("   Switched Layer:", subLayer:Name(), " [--] @ ", when)
                                switchedVisible[takeName][subLayerUUID][when] = false
                            end
                        end
                    end
                end
            end

            -- Pre Merge Switch Layer visibility with decendent faux subLayer visibility, for cases were
            for uuid, _ in pairs(take) do
                -- local switchLayer = moho:LayerAsSwitch(thisLayer)
                local function PreMergeSwitch(layer, switchedUUID)
                    local groupLayer = moho:LayerAsGroup(layer)
                    for j = 0, groupLayer:CountLayers() - 1 do -- loop switched layers (non recursive)
                        local subLayer = groupLayer:Layer(j)
                        local subLayerUUID = subLayer:UUID()
                        local thisUUID = switchedUUID or subLayerUUID
                        if (layerIsEnabled[subLayerUUID]) then
                            local thisLayeredState, thisSwitchedState = true, true
                            for when = startFrame, actionsDuration[takeName] do
                                if (layerVisible[takeName][subLayerUUID][when] ~= nil) then
                                    thisLayeredState = layerVisible[takeName][subLayerUUID][when]
                                end
                                if (switchedVisible[takeName][thisUUID][when] ~= nil) then
                                    thisSwitchedState = switchedVisible[takeName][thisUUID][when]
                                end
                                layerVisible[takeName][subLayerUUID][when] = thisLayeredState and thisSwitchedState
                            end

                            if subLayer:IsGroupType() and (layerAncestorType[subLayerUUID] == self.PARENTTYPE_SWITCH) then
                                PreMergeSwitch(subLayer, thisUUID)
                            end
                        end
                    end
                end
                PreMergeSwitch(layerByUUID[uuid])
            end
        end

        -- if (takeCount > 1) then moho.layer: ActivateAction("") end -- reset Action -- should not be needed here

        -- dprint("layerTXlates-pre: ", dump(layerTranslate))
        -- dprint("boneTXlates-pre: ", dump(boneTranslate))
        -- dprint("boneRotates-pre: ", dump(boneRotate))

        -- dprint("pre layerVisible: ", dump(layerVisible))

        if (moho.frame ~= startedFrame) then
            moho:SetCurFrame(startedFrame)
        end

        -- dprint_("layerRotates: ", dump(layerRotate))
        -- dprint_("pre OptimizeThis ...")

        OptimizeThis(layerTranslate, {
            chanName = "layer Translate",
            is_xyz = true
        })
        OptimizeThis(layerRotate, {
            chanName = "layer Rotate",
            is_xyz = true
        })
        OptimizeThis(layerScale, {
            chanName = "layer Scale",
            is_xyz = true
        })
        OptimizeThis(layerVisible, {
            chanName = "layer Visible",
            is_xyz = false,
            is_bool = true,
            keep_same = false
        }) -- #550711 missing End frame
        OptimizeThis(boneTranslate, {
            chanName = "bone Translate",
            is_xyz = true,
            is_bone = true,
            keep_pose = true,
            is_dbug = false
        }) -- #550320 temp out for Bone Pose. #550710 SameOnly try (#550731 why del keys False)
        OptimizeThis(boneRotate, {
            chanName = "bone Rotate",
            is_xyz = false,
            is_bone = true,
            del_keys = true,
            keep_pose = true
        })
        -- OptimizeThis(boneScale, { chanName = "bone Scale", is_xyz = false, is_bone = true, keep_pose = true, del_keys = false })       --#550808 (out) currently compound Table .myScale  etc.
        OptimizeThis(boneEndFlip, {
            chanName = "bone End Flip",
            is_xyz = false,
            is_bone = true,
            is_bool = true,
            default_val = false
        })
        OptimizeThis(boneSideFlip, {
            chanName = "bone Side Flip",
            is_xyz = false,
            is_bone = true,
            is_bool = true,
            default_val = false
        })

        -- dprint_("layerRotates: ", dump(layerRotate))

        -- Gather Bone Anti-Scale data #550810
        for takeName, take in pairs(boneScale) do
            for uuid, bones in pairs(take) do
                for iBone, whens in pairs(bones) do
                    local parentID = bonesScaled[uuid][iBone].parentID
                    for whenx, vals in pairs(whens) do
                        if (whenx ~= zero10M) then
                            local myScale = boneScale[takeName][uuid][iBone][whenx].myScale
                            local upScale = (parentID > -1) and boneScale[takeName][uuid][parentID][whenx].myScale or 1
                            local angleDeg90 = ssRound(math.deg(boneScale[takeName][uuid][iBone][whenx].angle or 0)) %
                                90
                            if bonesScaled[uuid][iBone].is_selected and (startedFrame == 0 or whenx == startedFrame) then
                                -- dprint_("boneScales: ", takeName, boneLayerName, bonesScaled[uuid][iBone].name, " #", whenx, dump(vals), 1 / upScale, " @ ", angleDeg90, "°")
                            end
                            if (myScale ~= 1) then
                                bonesScaled[uuid][iBone].is_scaled = true
                            end
                            if (upScale ~= 1) then
                                bonesScaled[uuid][iBone].anti_scaled = true
                                if not isSame(angleDeg90) then
                                    bonesScaled[uuid][iBone].is_pinned = true
                                end
                            end
                        end
                    end
                end
            end
        end

        -- dprint("pst layerVisible: ", dump(layerVisible))
        -- #550713 Get inherited Switch/Group Layer visibility for subLayers (for potential Rigged disposed Group layers)
        local function GetInheritLayerVisbility(layer, params)
            params.indent = params.indent or 0
            local thisLayerUUID = layer:UUID()
            if layerIsEnabled[thisLayerUUID] then
                local isGroupLayer = layer:IsGroupType()
                local isBoneLayer
                if isGroupLayer then
                    local boneLayer = moho:LayerAsBone(layer)
                    local skel = boneLayer and boneLayer:Skeleton()
                    local boneCount = skel and skel:CountBones() or 0
                    isBoneLayer = boneCount > 0
                end
                local inheritChild = isGroupLayer and not isBoneLayer -- to Children
                -- dprintf(spaces .. "GetInheritLayerVisbility: %s @ %s - Inherit Up:%s / Dn:%s", layerName, thisLayerUUID, inheritParent, inheritChild)

                if params.parentUUID then
                    for _, takeName in ipairs(takeNames) do
                        if layerFauxVisible[takeName][thisLayerUUID] and layerVisible[takeName][thisLayerUUID] then
                            local thisLayeredState, thisParentState = true, true
                            for when = startFrame, actionsDuration[takeName] do
                                if (layerVisible[takeName][thisLayerUUID][when] ~= nil) then
                                    thisLayeredState = layerVisible[takeName][thisLayerUUID][when]
                                end
                                if layerFauxVisible[takeName][params.parentUUID] and
                                    (layerFauxVisible[takeName][params.parentUUID][when] ~= nil) then
                                    thisParentState = layerFauxVisible[takeName][params.parentUUID][when]
                                end
                                layerFauxVisible[takeName][thisLayerUUID][when] = thisLayeredState and thisParentState
                            end
                            -- dprint_(spaces .. "  FauxVisible: ", thisLayerName, dump(layerFauxVisible[takeName][thisLayerUUID]))
                        end
                    end
                end

                if isGroupLayer then
                    local groupLayer = moho:LayerAsGroup(layer)
                    if (groupLayer:GetGroupMask() == MOHO.GROUP_MASK_NONE) then
                        for j = groupLayer:CountLayers() - 1, 0, -1 do
                            local _params = {}
                            _params.indent = params.indent + 4
                            _params.inherit = inheritChild
                            _params.parentUUID = thisLayerUUID
                            GetInheritLayerVisbility(groupLayer:Layer(j), _params)
                        end
                    end
                end
            end
        end

        DeepCopyDict(layerVisible, layerFauxVisible) -- Copy LayerVisible to layerFauxVisible
        for i = moho.document:CountLayers() - 1, 0, -1 do
            GetInheritLayerVisbility(moho.document:Layer(i), {})
        end

        OptimizeThis(layerFauxVisible, {
            chanName = "Faux Visible",
            is_xyz = false,
            is_bool = true,
            keep_same = false
        })
        -- dprint("pst fauxVisible: ", dump(layerFauxVisible))
        -- dprint("pst2 fauxVisible: ", dump(layerFauxVisible))

        OptimizeThis(layerVisibleNG, {
            chanName = "layer Visible",
            is_xyz = false,
            is_bool = true,
            keep_same = false
        })
        -- dprint("last layerVisibleNG: ", dump(layerVisibleNG))

        -- TEST #550720 Swap our layerVisible with layerVisibleNG
        layerVisible = layerVisibleNG

        -- force 'enabled' Switched subLayers to be not visible if not keyed
        for takeName, take in pairs(layerSwitch) do
            for uuid, _ in pairs(take) do
                local function DisableSwitchSubs(layer)
                    local groupLayer = moho:LayerAsGroup(layer)
                    for j = 0, groupLayer:CountLayers() - 1 do -- loop switched layers
                        local subLayer = groupLayer:Layer(j)
                        local subLayerUUID = subLayer:UUID()
                        if (layerIsEnabled[subLayerUUID]) then
                            if (layerVisible[takeName][subLayerUUID][startFrame] == nil) then
                                layerVisible[takeName][subLayerUUID][startFrame] = false
                            end
                        end
                        if subLayer:IsGroupType() and (layerAncestorType[subLayerUUID] == self.PARENTTYPE_SWITCH) then
                            DisableSwitchSubs(subLayer)
                        end
                    end
                end
                DisableSwitchSubs(layerByUUID[uuid])
            end
        end

        dprint("Process AllLayers [", "AllTakes", "] - ", (false and "PREP" or "CORE"), " : ",
            false and "SHALLOW" or "DEEP")
        zOffset = 0 -- reset zOffset
        for i = moho.document:CountLayers() - 1, 0, -1 do
            ProcessAllLayers(moho.document:Layer(i), {
                parent_type = self.PARENTTYPE_ROOT
            })
        end
        -- deghost Visibility / Bone Flip nodes
        for _, ghostNode in ipairs(ghostsNode) do
            -- dprintf("GhostNode: [%d] %s, pChild: [%s] (old/new childID: #%s --» #%d), myChildsID: #%d", _, ghostNode.name, ghostNode.parentChildsID,
            --     ghostNode.parentChilds and ghostNode.parentChilds[ghostNode.parentChildsID] or "-nil-", #nodesNode, ghostNode.childID)
            -- dprint_(" ParentChilds: ", dump(ghostNode.parentChilds))
            if (ghostNode.parentChilds and ghostNode.parentChilds[ghostNode.parentChildsID]) then
                local newChildID = #nodesNode
                table.insert(nodesNode, {
                    [ndx("name")] = ghostNode.name,
                    children = { ghostNode.childID }
                })
                ghostNode.children = { ghostNode.childID }

                ghostNode.parentChilds[ghostNode.parentChildsID] =
                    newChildID -- update parent childs list (remove/replace old child)

                for _, animChanNode in ipairs(ghostNode.animChanNodes) do
                    animChanNode.target.node = newChildID
                end
            end
        end
        ghostsNode = nil -- clear ghosts

        -------
        ---@ Process the layers

        local bufferNode = AddBuffer("super") -- Super Uni buffer

        -----------------------------------
        -- Geometry Data buffer / view
        -----------------------------------

        -- local bufferGeomNode
        -- bufferNode                                   --   = Add Buffer("geom") -- geom buffer

        -- local indices                = { 0, 1, 2, 1, 3, 2 }                                   -- scalar
        -- local position               = { { 0, 0, 0 }, { 1, 0, 0 }, { 0, 1, 0 }, { 1, 1, 0 } } -- vec3 ? Todo this is simple rect
        -- local texture0              = { { 0, 1 }, { 1, 1 }, { 0, 0 }, { 1, 0 } }             -- vec2

        -- encode Index, Position & Texture data
        local pIndxLen, pPosLen, pTxtrLen, pMorphLen = 0, 0, 0, 0
        local pIndxData, pPosData, pTxtrData, morphData = "", "", "", ""
        for _, geomData in ipairs(geometryData) do
            pIndxLen = pIndxLen + geomData.pIndxLen
            pIndxData = pIndxData .. geomData.pIndxData

            pPosLen = pPosLen + geomData.pPosLen
            pPosData = pPosData .. geomData.pPosData

            pTxtrLen = pTxtrLen + geomData.pTxtrLen
            pTxtrData = pTxtrData .. geomData.pTxtrData

            if (geomData.pMorphCount and geomData.pMorphCount > 0 and geomData.pMorphLen > 0) then
                morphData = morphData .. geomData.pMorphData
                pMorphLen = pMorphLen + geomData.pMorphLen
            end

            accessorsNode[geomData.accessor].bufferView = 0                 -- Indx
            accessorsNode[geomData.accessor + 1].bufferView = 1             -- Pos
            accessorsNode[geomData.accessor + 2].bufferView = 2             -- Txtr
            for morph = 1, geomData.pMorphCount or 0 do
                accessorsNode[geomData.accessor + 2 + morph].bufferView = 3 -- Morph
            end
        end

        local buffviewGeomIndxNode = AddBufferView("geomIndx", {
            target = self.EL_ARRAY_BUFFER
        })
        local buffviewGeomPosNode = AddBufferView("geomPos", {
            byteStride = 12,
            target = self.ARRAY_BUFFER
        })
        local buffviewGeomTxtrNode = AddBufferView("geomTxtr", {
            byteStride = 8,
            target = self.ARRAY_BUFFER
        })

        local buffviewMorphNode = nil
        if (pMorphLen > 0) then
            buffviewMorphNode = AddBufferView("morphPos", {
                byteStride = 12,
                target = self.ARRAY_BUFFER
            })
        end

        buffviewGeomIndxNode.byteOffset = 0
        buffviewGeomIndxNode.byteLength = pIndxLen
        local indxPadLength = (4 - ((buffviewGeomIndxNode.byteOffset + pIndxLen) % 4)) % 4

        buffviewGeomPosNode.byteOffset = buffviewGeomIndxNode.byteOffset + pIndxLen + indxPadLength
        buffviewGeomPosNode.byteLength = pPosLen
        local posPadLength = (4 - ((buffviewGeomPosNode.byteOffset + pPosLen) % 4)) % 4

        buffviewGeomTxtrNode.byteOffset = buffviewGeomPosNode.byteOffset + pPosLen + posPadLength
        buffviewGeomTxtrNode.byteLength = pTxtrLen
        local texPadLength = (4 - ((buffviewGeomTxtrNode.byteOffset + pPosLen) % 4)) % 4

        -- bufferGeomNode.uri = self.BASE64_HEADER .. b64Data
        if (buffviewMorphNode) then
            buffviewMorphNode.byteOffset = buffviewGeomTxtrNode.byteOffset + pTxtrLen + texPadLength
            buffviewMorphNode.byteLength = pMorphLen
            bufferData = pIndxData .. string.rep("\0", indxPadLength) .. pPosData .. string.rep("\0", posPadLength) ..
                pTxtrData .. string.rep("\0", texPadLength) .. morphData
        else
            bufferData = pIndxData .. string.rep("\0", indxPadLength) .. pPosData .. string.rep("\0", posPadLength) ..
                pTxtrData
        end

        -- local b64Data = base64.encode(pIndxData .. pPosData .. pTxtrData)
        -- bufferNode.uri = self.BASE64_HEADER .. b64Data
        -- bufferNode.byteLength = pIndxLen + pPosLen + pTxtrLen

        -----------------------------------
        -- Joints + Weights buffer / view
        -----------------------------------
        -- dprint("--->> Joints + Weights buffer / view")
        if (#jointsData > 0) then
            local buffviewJointsNode = {
                [ndx("name")] = "joints",
                buffer = 0,     -- #buffersNode,
                byteStride = 8, -- 2x4
                byteOffset = -1,
                byteLength = -1
            }
            table.insert(buffviewsNode, buffviewJointsNode)

            local buffviewWeightsNode = {
                [ndx("name")] = "weights",
                buffer = 0,      -- #buffersNode,
                byteStride = 16, -- 4x4
                byteOffset = -1,
                byteLength = -1
            }
            table.insert(buffviewsNode, buffviewWeightsNode)

            -- encode Bone Joints Data
            -- Late Joint Remap
            local pJointLen, pWeightLen, pJointData, pWeightData = 0, 0, "", ""
            for _, jointData in ipairs(jointsData) do
                pJointLen = pJointLen + jointData.pJointLen
                pWeightLen = pWeightLen + jointData.pWeightLen
                local _JointData = ""
                -- dprint("", jointData.meshName)
                for _, data in ipairs(jointData.joints0) do
                    local boneNames = ""
                    local allNull = true
                    for _, val in ipairs(data) do
                        if (val == -1) then
                            data[_] = 0
                            -- dprint("  bone: ", "--?none?--")
                        else
                            data[_] = boneJointMap[val]
                            allNull = false
                            -- dprint("  bone: ", boneNameMap[val])
                            boneNames = boneNames .. boneNameMap[val] .. ", "
                        end
                    end
                    _JointData = _JointData .. string.pack("<HHHH", table.unpack(data)) -- U_SHORT (2)
                    -- dprintf("  v%02d  weightOu: %s -- jointsOu: %s %s", _ - 1, table.concat(jointData.weight0[_], ","), table.concat(data, ","), boneNames)
                end
                pJointData = pJointData .. _JointData                                 -- jointData.pJointData
                pWeightData = pWeightData .. jointData.pWeightData
                accessorsNode[jointData.accessor].bufferView = #buffviewsNode - 2     -- J0
                accessorsNode[jointData.accessor + 1].bufferView = #buffviewsNode - 1 -- W0
            end

            buffviewJointsNode.byteOffset = #bufferData -- 0
            buffviewJointsNode.byteLength = pJointLen
            buffviewWeightsNode.byteOffset = buffviewJointsNode.byteOffset + pJointLen
            buffviewWeightsNode.byteLength = pWeightLen
            bufferData = bufferData .. pJointData .. pWeightData
        end

        -----------------------------------
        -- Animation buffer / view
        -----------------------------------
        local buffviewAnimNode = nil
        if (#animationsData > 0) then
            buffviewAnimNode = AddBufferView("anim", {
                byteOffset = #bufferData
            }) -- 0

            local pLen = 0
            local pData = ""
            for _, animData in ipairs(animationsData) do
                local pWhen, pVals = "", ""
                local dCount = #animData.when
                --todo: Review the len
                pLen = pLen + dCount * self.FLOAT_WIDTH
                local fmt = string.rep("f", dCount)
                pWhen = string.pack("<" .. fmt, table.unpack(animData.when))
                -- print("animData.vals: ", #animData.vals)
                for _, valA in ipairs(animData.valsA) do
                    fmt = string.rep("f", animData.vWidth)
                    pVals = pVals .. string.pack("<" .. fmt, table.unpack(valA)) -- val.x, val.y, val.z --todo v2 .. v4
                    pLen = pLen + self.FLOAT_WIDTH * animData.vWidth
                end

                --printf("after packing")
                pData = pData .. pWhen .. pVals
                accessorsNode[animData.accessor].bufferView = #buffviewsNode - 1     -- time
                accessorsNode[animData.accessor + 1].bufferView = #buffviewsNode - 1 -- trans
            end
            -- dprint(b64Data)

            buffviewAnimNode.byteLength = pLen
            bufferData = bufferData .. pData
        end

        -----------------------------------
        -- Build Main glTF Structure
        -----------------------------------

        local samplersNode = { {
            -- magFilter = self.FILTR_LINEAR,
            -- minFilter = self.FILTR_LINR_LINR,
            wrapS = self.WRAP_CLAMP_EDGE, -- self.WRAP_REPEAT
            wrapT = self.WRAP_CLAMP_EDGE
        } }

        local assetNode = {
            [ndx("generator")] = "Moho glTF Exporter (" .. self.APP_Version .. ") by SimplSam :: Lost Marble LLC",
            [ndx("copyright")] = self.gltf_copyright or "",
            [ndx("version")] = "2.0",
            [ndx("extras")] = extrasNode
        }
        ---
        exportNode[ndx("asset")] = assetNode
        exportNode[ndx("scene")] = 0
        exportNode[ndx("scenes")] = { {
            [ndx("name")] = "Scene",
            nodes = sceneNodes
        } }
        exportNode[ndx("nodes")] = nodesNode
        exportNode[ndx("meshes")] = meshesNode
        exportNode[ndx("materials")] = materialsNode
        exportNode[ndx("textures")] = texturesNode
        exportNode[ndx("images")] = imagesNode
        exportNode[ndx("samplers")] = samplersNode

        -- = Animations
        for _, take in pairs(animTakesData) do
            -- dprint("-= AnimTake: ", take._sort)
            if (take.channels and #take.channels > 0) then
                -- dprint("   .. AnimTake: ", take._sort)
                table.insert(animTakesNode, take)
            end
        end
        table.sort(animTakesNode, function(a, b)
            return a._sort < b._sort
        end)
        for _, take in ipairs(animTakesNode) do
            take._sort = nil -- remove
        end

        if (#animTakesNode > 0) then
            exportNode[ndx("animations")] = animTakesNode
        end

        -- = Skins
        if (#skinsNode > 0) then
            local skins = {}
            local invBinder = 0

            local pLen = 0
            local pData = ""
            local dCount = #invBindsData[1]
            local quantDataWidth = self.FLOAT_WIDTH * dCount
            local fmt = string.rep("f", dCount) -- * self.QUANTITY_WIDTHS[self.TYPE_MAT4]
            local buffviewInvBindNode = AddBufferView("invBind", {
                byteOffset = #bufferData
            }) -- 0

            for iSkin, uuid in ipairs(skinsNode) do
                invBindAccessorRef = #accessorsNode
                local jCount = #jointNodeMap[uuid]
                AddAccessor("invBind" .. iSkin, jCount, pLen, self.FLOAT, self.TYPE_MAT4, {
                    bufferView = #buffviewsNode - 1
                })
                for _ = 1, jCount do
                    invBinder = invBinder + 1
                    local invBindData = invBindsData[invBinder]
                    pLen = pLen + quantDataWidth
                    -- dprint("invBindData.vals: ", dump(invBindData))
                    pData = pData .. string.pack("<" .. fmt, table.unpack(invBindData))
                end
                table.insert(skins, {
                    joints = jointNodeMap[uuid],
                    inverseBindMatrices = invBindAccessorRef
                })
            end

            buffviewInvBindNode.byteLength = pLen
            bufferData = bufferData .. pData

            exportNode[ndx("skins")] = skins
        end

        exportNode[ndx("accessors")] = accessorsNode
        exportNode[ndx("bufferViews")] = buffviewsNode
        exportNode[ndx("buffers")] = buffersNode
        exportNode[ndx("extensionsUsed")] = { "KHR_materials_unlit" }

        local b64Data = base64.encode(bufferData)
        bufferNode.uri = self.BASE64_HEADER .. b64Data
        bufferNode.byteLength = #bufferData

        ---@format disable-next
        local jsonStr = json.stringify(exportNode):gsub("\"__SS_%d+__", "\"") -- remove dict indexes
        ---@format disable-next
        jsonStr = jsonStr:gsub(", ", ",\n"):gsub("\n \n", "\n"):gsub("{", "{\n"):gsub("%]", "\n]") -- Simple Beautify / Pretty

        -- print(jsonStr) -- Write JSON to file
        local _mString = table.concat({ jsonStr }, " ")
        gltffile:write(_mString)
        gltffile:close()

        -- -- Create .glb file (using .gtlf)
        local function readBinaryFile(_binPath)
            local binfile = io.open(_binPath, "rb")
            if (binfile) then
                local data = binfile:read("*all")
                binfile:close()
                return data
            end
        end

        if (self.doGLBFile) then
            local glFile = self.gltf_folderPath .. self.fileName
            -- local glTFile = glFile .. ".gltf" -- (self.doFBF and "__fbf.gltf" or ".gltf") ou #550410
            local glBFile = glFile .. ".glb" -- (self.doFBF and "__fbf.glb" or ".glb")

            local function CreateGLB()
                local glbHeader = {
                    magic = self.HEADER_GLTF,
                    version = 2,
                    length = -1 -- Will be calculated later
                }

                local imagesData = {}
                for _, image in ipairs(imagesNode) do
                    -- dprint("reading: ... " .. self.gltf_folderPath .. image.uri)
                    local imgData = readBinaryFile(self.gltf_folderPath .. image.uri)
                    if (imgData) then
                        table.insert(imagesData, imgData)
                    else
                        dprint("Error: Unable to read image file: " .. self.gltf_folderPath .. image.uri)
                    end
                end

                -- Create bufferViews for images
                local byteOffset = #bufferData

                -- Images
                for _, imageData in ipairs(imagesData) do
                    table.insert(buffviewsNode, {
                        buffer = 0, -- #buffersNode
                        byteOffset = byteOffset,
                        byteLength = #imageData
                    })
                    bufferData = bufferData .. imageData
                    byteOffset = byteOffset + #imageData

                    imagesNode[_].uri = nil
                    imagesNode[_].bufferView = #buffviewsNode - 1
                end

                local binaryPadLength = (4 - (#bufferData % 4)) % 4
                local binaryChunkData = bufferData .. string.rep("\0", binaryPadLength)
                buffersNode[1] = {
                    byteLength = #binaryChunkData
                }                                                               -- erase & rewrite bufferNode to length ref only

                jsonStr = json.stringify(exportNode):gsub("\"__SS_%d+__", "\"") -- remove dict indexes
                jsonStr = jsonStr:gsub(", ", ","):gsub("\n \n", "")

                local jsonChunkData = jsonStr
                local jsonPadLength = (4 - (#jsonChunkData % 4)) % 4
                jsonChunkData = jsonChunkData .. string.rep(" ", jsonPadLength)

                glbHeader.length = 28 + #jsonChunkData + #binaryChunkData -- headers + data + data
                dprintf("GLB Len: %.1f KB, jsonChunk Len: %.1f KB, binChunk Len: %.1f KB", glbHeader.length / 1024,
                    #jsonChunkData / 1024, #binaryChunkData / 1024)

                local glbfile = io.open(glBFile, "wb")
                if glbfile then
                    glbfile:write(string.pack("<I4I4I4", glbHeader.magic, glbHeader.version, glbHeader.length))
                    glbfile:write(string.pack("<I4I4", #jsonChunkData, self.HEADER_JSON))
                    glbfile:write(jsonChunkData)
                    glbfile:write(string.pack("<I4I4", #binaryChunkData, self.HEADER_BIN))
                    glbfile:write(binaryChunkData)
                    glbfile:close()
                end
            end

            CreateGLB()
            printf(".glb file created: %s", glBFile)
            -- Delete the image folder, if there's no gltf present and we're note exporting gltf as well
            if (not self.doGLTFFile) then
                local imgFolderName = self.gltf_folderPath .. self.fileName .. "__gltf"
                local gltfName = self.gltf_folderPath .. self.fileName .. ".gltf"

                function fileExists(name)
                    local f=io.open(name,"r")
                    if f~=nil then 
                        io.close(f)
                        return true 
                    else 
                        return false 
                    end
                end

                -- No way to remove non-empty folders with just os, and no point
                -- in bringing other libraries just for that. Use command line tools
                local function deleteFolder(folder)
                    local isWindows = package.config:sub(1,1) == "\\"
                    if isWindows then
                        os.execute('rmdir /s /q "' .. folder .. '"')
                    else
                        os.execute('rm -rf "' .. folder .. '"')
                    end
                end


                if not fileExists(gltfName) then
                    deleteFolder(imgFolderName)
                end
                
            end
        end

        -- post cleanup
        if (not self.doGLTFFile) then
            os.remove(gltfFilePath)
        end

        eTimeTot = os.clock()
        return self.gltf_folderPath .. self.fileName .. (self.doGLBFile and ".glb" or ".gltf")
    end --
    local outputPath = ExportGLTF()
    dumpLog()
    moho:PresentFile(outputPath)
end

-- **************************************************
-- Main Dialog
-- **************************************************

SS_glTFExportDialog.GLTF_ = MOHO.MSG_BASE
SS_glTFExportDialog.GLTF_EXPORTGLB = SS_glTFExportDialog.GLTF_ + 01
SS_glTFExportDialog.GLTF_EXPORTGLTF = SS_glTFExportDialog.GLTF_ + 02
SS_glTFExportDialog.GLTF_EXPORTPNG = SS_glTFExportDialog.GLTF_ + 03
SS_glTFExportDialog.GLTF_EXPORTTAKES = SS_glTFExportDialog.GLTF_ + 04
SS_glTFExportDialog.GLTF_FBF = SS_glTFExportDialog.GLTF_ + 05
SS_glTFExportDialog.GLTF_FBFSTEP = SS_glTFExportDialog.GLTF_ + 06
SS_glTFExportDialog.GLTF_GRID = SS_glTFExportDialog.GLTF_ + 07
SS_glTFExportDialog.GLTF_RENDER = SS_glTFExportDialog.GLTF_ + 08
SS_glTFExportDialog.GLTF_SCALE = SS_glTFExportDialog.GLTF_ + 09
SS_glTFExportDialog.GLTF_ZOFFSET = SS_glTFExportDialog.GLTF_ + 10
SS_glTFExportDialog.GLTF_LOGLEVEL = SS_glTFExportDialog.GLTF_ + 11
SS_glTFExportDialog.GLTF_LOGDELAYED = SS_glTFExportDialog.GLTF_ + 12

SS_glTFExportDialog.GLTF_FILENAME = SS_glTFExportDialog.GLTF_ + 13
SS_glTFExportDialog.GLTF_PATHNAME = SS_glTFExportDialog.GLTF_ + 14
SS_glTFExportDialog.GLTF_RESETFILE = SS_glTFExportDialog.GLTF_ + 15
SS_glTFExportDialog.GLTF_RESETPATH = SS_glTFExportDialog.GLTF_ + 16
SS_glTFExportDialog.GLTF_SETPATH = SS_glTFExportDialog.GLTF_ + 17

SS_glTFExportDialog.GLTF_RESET = SS_glTFExportDialog.GLTF_ + 18
SS_glTFExportDialog.GLTF_MAX_ = SS_glTFExportDialog.GLTF_ + 19

SS_glTFExportDialog.GLTF_LOGLEVELS_ = SS_glTFExportDialog.GLTF_MAX_ + 10
SS_glTFExportDialog.GLTF_LOGLEVELS_MAX_ = SS_glTFExportDialog.GLTF_LOGLEVELS_ + 10

SS_glTFExportDialog.GLTF_RERENDER_ = SS_glTFExportDialog.GLTF_LOGLEVELS_MAX_ + 10
SS_glTFExportDialog.GLTF_RERENDER_MAX_ = SS_glTFExportDialog.GLTF_RERENDER_ + 10

SS_glTFExportDialog.GLTF_PATH_ = SS_glTFExportDialog.GLTF_RERENDER_MAX_ + 10
SS_glTFExportDialog.GLTF_PATH_ADD = SS_glTFExportDialog.GLTF_PATH_ + 01
SS_glTFExportDialog.GLTF_PATH_DEL = SS_glTFExportDialog.GLTF_PATH_ + 02
SS_glTFExportDialog.GLTF_PATH_DIV = SS_glTFExportDialog.GLTF_PATH_ + 03
SS_glTFExportDialog.GLTF_PATH_SAMEAS_ = SS_glTFExportDialog.GLTF_PATH_ + 04
SS_glTFExportDialog.GLTF_PATH_MAX_ = SS_glTFExportDialog.GLTF_PATH_ + 99

SS_glTFExportDialog.GLTF_PATH_SAMEAS_ID = 0
---@format disable

function SS_glTFExportDialog:BuildPathMenu(_menu)
    _menu:AddItem("📂 Choose Folder...", 0, self.GLTF_PATH_ADD) -- 🖫 save
    _menu:AddItem(" ⌫ Remove selected", 0, self.GLTF_PATH_DEL)
    _menu:AddItem("", 0, self.GLTF_PATH_DIV)
    _menu:AddItem("<Same as project file>", 0, self.GLTF_PATH_SAMEAS_ + self.GLTF_PATH_SAMEAS_ID)

    if (#SS_glTFExport.gltf_pathList > 0) then
        for i, label in ipairs(SS_glTFExport.gltf_pathList) do
            if (i < (self.GLTF_PATH_MAX_ - self.GLTF_PATH_SAMEAS_)) then -- todo prevent @ save
                _menu:AddItem(label, 0, self.GLTF_PATH_SAMEAS_ + i)
            else
                break
            end
        end
    end
end

function SS_glTFExportDialog:new(moho)
    local d = LM.GUI.SimpleDialog("glTF Export Options ", SS_glTFExportDialog)
    local l = d:GetLayout() --- @type LM.GUI.LM_LayoutView

    l:PushH()
    l:PushV()
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_Output=Output: ")), LM.GUI.ALIGN_LEFT)
    l:AddChild(LM.GUI.StaticText(""))
    l:Pop()

    l:PushV() -- Left Pane
    d.gltf_exportGLBCheck = LM.GUI.CheckBox(
        MOHO.Localize("/Scripts/GLTF/Check_ExportGLB=export .GLB"),
        d.GLTF_EXPORTGLB
    )
    l:AddChild(d.gltf_exportGLBCheck, LM.GUI.ALIGN_LEFT, 0)

    d.gltf_FBFCheck = LM.GUI.CheckBox(
        MOHO.Localize("/Scripts/GLTF/Check_BakeEveryFrame=Bake every frame"),
        d.GLTF_FBF
    )
    l:AddChild(d.gltf_FBFCheck, LM.GUI.ALIGN_LEFT, 0)
    d.gltf_FBFCheck:SetToolTip(
        MOHO.Localize("/Scripts/GLTF/Tooltip_BakeEveryFrame=Bakes every frame into the GLTF file according to the Motion Graph.")
    )
    l:Pop()

    l:PushV() -- mid
    d.gltf_exportGLTFCheck = LM.GUI.CheckBox(
        MOHO.Localize("/Scripts/GLTF/Check_ExportGLTF=export .GLTF"),
        d.GLTF_EXPORTGLTF
    )
    l:AddChild(d.gltf_exportGLTFCheck, LM.GUI.ALIGN_LEFT, 0)

    l:PushH()
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_InterpolationStep=Interpolation Step")), LM.GUI.ALIGN_LEFT, 0)
    d.gltf_FBFStepInput = LM.GUI.TextControl(
        6, "0000", d.GLTF_FBFSTEP, LM.GUI.FIELD_UINT, ""
    )
    l:AddChild(d.gltf_FBFStepInput, LM.GUI.ALIGN_LEFT, 0)
    d.gltf_FBFStepInput:SetToolTip(
        MOHO.Localize("/Scripts/GLTF/Tooltip_InterpolationStep=Interval step for 'Bake every frame' option. A keyframe will be generated every X frames.")
    )
    l:Pop()
    l:Pop()

    l:Pop()

    l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)

    l:PushH(LM.GUI.ALIGN_LEFT, 08)
    l:PushV()
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_Textures=Textures: ")), LM.GUI.ALIGN_LEFT)
    l:AddChild(LM.GUI.StaticText(""))
    l:AddChild(LM.GUI.StaticText(""))
    l:Pop()

    l:PushV()
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_ReRenderTextures=Re-Render Textures")), LM.GUI.ALIGN_LEFT, 0)
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_ZOffsetFactor=Z offset factor")), LM.GUI.ALIGN_LEFT, 0)
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_FlipZOrder=Flip Z Order")), LM.GUI.ALIGN_LEFT, 0)
    l:Pop()

    l:PushV()
    d.gltf_renderMenu = LM.GUI.Menu("")
    for level, label in ipairs(SS_glTFExport.RE_RENDER_STR) do
        d.gltf_renderMenu:AddItem(
            label,
            0,
            self.GLTF_RERENDER_ + level
        )
    end
    d.gltf_renderMenuPopup = LM.GUI.PopupMenu(80, true)
    d.gltf_renderMenuPopup:SetMenu(d.gltf_renderMenu)
    l:AddChild(d.gltf_renderMenuPopup, LM.GUI.ALIGN_LEFT, 0)

    d.gltf_zOffsetInput = LM.GUI.TextControl(3, "0000", d.GLTF_ZOFFSET, LM.GUI.FIELD_UINT, "")
    d.gltf_zOffsetInput:SetToolTip(
        MOHO.Localize("/Scripts/GLTF/Tooltip_ZOffset=The distance between each mesh generated according to their layer order.")
    )
    l:AddChild(d.gltf_zOffsetInput, LM.GUI.ALIGN_LEFT, 0)

    d.gltf_flipZOrderCheck = LM.GUI.CheckBox(
        MOHO.Localize(""),
        d.GLTF_FBF
    )
    l:AddChild(d.gltf_flipZOrderCheck, LM.GUI.ALIGN_LEFT, 0)

    l:Pop()

    l:PushV()
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_TextureScaling=Texture Scaling")), LM.GUI.ALIGN_LEFT, 0)
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_MeshDensity=Mesh Density")), LM.GUI.ALIGN_LEFT, 0)
    l:Pop()

    l:PushV()
    d.gltf_scaleInput = LM.GUI.TextControl(3, "0000", d.GLTF_SCALE, LM.GUI.FIELD_FLOAT, "")
    l:AddChild(d.gltf_scaleInput, LM.GUI.ALIGN_LEFT, 0)
    d.gltf_scaleInput:SetPercentageMode(true)
    d.gltf_scaleInput:SetWheelInc(10)
    d.gltf_gridDensityInput = LM.GUI.TextControl(3, "0000", d.GLTF_GRID, LM.GUI.FIELD_UINT, "")
    l:AddChild(d.gltf_gridDensityInput, LM.GUI.ALIGN_LEFT, 0)
    d.gltf_gridDensityInput:SetToolTip(
        MOHO.Localize("/Scripts/GLTF/Tooltip_GridDensity=The polygon resolution per 1000 pixels per axis. Higher values increase the number of polygons.")
    )
    l:Pop()
    l:Pop()

    l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)

    -- File / Folder
    l:PushH(LM.GUI.ALIGN_FILL, 08)
    l:PushV()
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_Filename=Filename:")), LM.GUI.ALIGN_LEFT)
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_Folder=Folder:")), LM.GUI.ALIGN_LEFT)
    l:Pop()
    l:PushV()
    l:PushH()
    d.gltf_fileNameText = LM.GUI.TextControl(280, "<file>", d.GLTF_FILENAME, LM.GUI.FIELD_TEXT, "")
    l:AddChild(d.gltf_fileNameText, LM.GUI.ALIGN_FILL, 0)
    l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_Extension=.glb / .gltf")), LM.GUI.ALIGN_LEFT, 0)
    l:Pop()
    l:PushH()
    d.gltf_pathMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/GLTF/Menu_Path=--Path--"))
    self:BuildPathMenu(d.gltf_pathMenu)
    d.gltf_pathMenuPopup = LM.GUI.PopupMenu(380, true)
    d.gltf_pathMenuPopup:SetMenu(d.gltf_pathMenu)
    l:AddChild(d.gltf_pathMenuPopup)
    l:Pop()
    l:Pop()
    l:Pop()

    l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)

    -- Comment and Copyright section
    d.gltf_commentText = LM.GUI.TextControl(30, "", 0, LM.GUI.FIELD_TEXT,
        MOHO.Localize("/Scripts/GLTF/Label_Comment=Comment:"))
    l:AddChild(d.gltf_commentText, LM.GUI.ALIGN_FILL, 0)

    d.gltf_copyrightText = LM.GUI.TextControl(30, "", 0, LM.GUI.FIELD_TEXT,
        MOHO.Localize("/Scripts/GLTF/Label_Copyright=Copyright:"))
    l:AddChild(d.gltf_copyrightText, LM.GUI.ALIGN_FILL, 0)
    l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)

    -- Log Level (Disabled for oficial release)
    if hasLogOption then
        l:PushH()
        l:PushV()
        l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/GLTF/Label_LogLevel=Log Level")), LM.GUI.ALIGN_LEFT, 0)
        l:Pop()
        l:PushV()
        d.gltf_logLevelMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/GLTF/Menu_LogLevel=Log Level"))
        for level, label in ipairs(SS_glTFExport.LOG_LEVELS_STR) do
            d.gltf_logLevelMenu:AddItem(
                label,
                0,
                self.GLTF_LOGLEVELS_ + level
            )
        end
        d.gltf_logLevelMenuPopup = LM.GUI.PopupMenu(120, true)
        d.gltf_logLevelMenuPopup:SetMenu(d.gltf_logLevelMenu)
        l:AddChild(d.gltf_logLevelMenuPopup, LM.GUI.ALIGN_LEFT, 0)
        l:Pop()
        l:Pop()
        l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)
    end
    
    l:PushH()
    l:PushV()
    d.resetButton = LM.GUI.ShortButton("Reset Settings", self.GLTF_RESET)
    d.resetButton:SetToolTip("Reset controls to Program Default")
    l:AddChild(d.resetButton, LM.GUI.ALIGN_FILL, 0)
    l:Pop()
    l:PushV()
    l:Pop()
    l:PushV()
    l:Pop()
    l:Pop()
    l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)
    return d
end

function SS_glTFExportDialog:UpdateWidgets()
    self.gltf_exportGLBCheck:SetValue(SS_glTFExport.gltf_exportGLB)
    self.gltf_exportGLTFCheck:SetValue(SS_glTFExport.gltf_exportGLTF)
    self.gltf_FBFCheck:SetValue(SS_glTFExport.gltf_FBF)
    self.gltf_FBFStepInput:SetValue(SS_glTFExport.gltf_FBFStep)
    self.gltf_gridDensityInput:SetValue(SS_glTFExport.gltf_gridDensity)

    self.gltf_renderMenu:UncheckAll() -- reqd 4 reset
    self.gltf_renderMenu:SetChecked(self.GLTF_RERENDER_ + SS_glTFExport.gltf_renderid, true)
    self.gltf_renderMenuPopup:Redraw()

    self.gltf_scaleInput:SetValue(SS_glTFExport.gltf_scale)
    self.gltf_zOffsetInput:SetValue(SS_glTFExport.gltf_zOffset)
    self.gltf_fileNameText:SetValue(SS_glTFExport.gltf_fileName)
    self.gltf_flipZOrderCheck:SetValue(SS_glTFExport.gltf_flipZOrder)

    self.gltf_pathMenu:UncheckAll()
    self.gltf_pathMenu:SetChecked(self.GLTF_PATH_SAMEAS_ + SS_glTFExport.gltf_pathChecked, true)
    self.gltf_pathMenuPopup:Redraw()
    if hasLogOption then
        self.gltf_logLevelMenu:UncheckAll()
        self.gltf_logLevelMenu:SetChecked(self.GLTF_LOGLEVELS_ + SS_glTFExport.gltf_logLevel, true)
        self.gltf_logLevelMenuPopup:Redraw()
    end
    -- enab/disab
    self.gltf_FBFStepInput:Enable(self.gltf_FBFCheck:Value())
    self.gltf_pathMenu:SetEnabled(self.GLTF_PATH_DEL, SS_glTFExport.gltf_pathChecked > self.GLTF_PATH_SAMEAS_ID)
end

function SS_glTFExportDialog:HandleMessage(msg)
    if msg == self.GLTF_FBF then
        self.gltf_FBFStepInput:Enable(self.gltf_FBFCheck:Value())

    elseif msg == self.GLTF_FBFSTEP then
        self:Validate(self.gltf_FBFStepInput, SS_glTFExport.MIN_GLTF_FBFSTEP, SS_glTFExport.MAX_GLTF_FBFSTEP)

    elseif msg == self.GLTF_GRID then
        self:Validate(self.gltf_gridDensityInput, SS_glTFExport.MIN_GLTF_GRID_DENSITY, SS_glTFExport.MAX_GLTF_GRID_DENSITY)

    elseif msg == self.GLTF_SCALE then
        self:Validate(self.gltf_scaleInput, SS_glTFExport.MIN_GLTF_SCALE, SS_glTFExport.MAX_GLTF_SCALE) -- 10% - 1000%

    elseif msg == self.GLTF_ZOFFSET then
        self:Validate(self.gltf_zOffsetInput, 1, SS_glTFExport.MAX_GLTF_ZOFFSET)

    elseif msg == self.GLTF_PATH_ADD then
        local path = LM.GUI.SelectFolder("Select Folder Path ..")
        self.gltf_pathMenu:UncheckAll()
        if path ~= "" then
            table.insert(SS_glTFExport.gltf_pathList, path)
            SS_glTFExport.gltf_pathChecked = #SS_glTFExport.gltf_pathList
            self.gltf_pathMenu:AddItem(path, 0, self.GLTF_PATH_SAMEAS_ + SS_glTFExport.gltf_pathChecked)
            self.gltf_pathMenu:SetEnabled(self.GLTF_PATH_DEL, SS_glTFExport.gltf_pathChecked > self.GLTF_PATH_SAMEAS_ID)
        end
        self.gltf_pathMenu:SetChecked(self.GLTF_PATH_SAMEAS_ + SS_glTFExport.gltf_pathChecked, true)
        self.gltf_pathMenuPopup:Redraw() -- else stays on 'Browse New ...

    elseif msg == self.GLTF_PATH_DEL then
        if (SS_glTFExport.gltf_pathChecked > self.GLTF_PATH_SAMEAS_ID) then
            table.remove(SS_glTFExport.gltf_pathList, SS_glTFExport.gltf_pathChecked) -- sanity?
            SS_glTFExport.gltf_pathChecked = self.GLTF_PATH_SAMEAS_ID
            self.gltf_pathMenu:RemoveAllItems()
            self:BuildPathMenu(self.gltf_pathMenu)
            self.gltf_pathMenu:SetChecked(self.GLTF_PATH_SAMEAS_ + SS_glTFExport.gltf_pathChecked, true)
            self.gltf_pathMenu:SetEnabled(self.GLTF_PATH_DEL, SS_glTFExport.gltf_pathChecked > self.GLTF_PATH_SAMEAS_ID)
            self.gltf_pathMenuPopup:Redraw()
        end

        -- GLTF_RESET
    elseif msg == self.GLTF_RESET then
        -- Reset UI Controls, but not the 'current' settings values
        self.gltf_exportGLBCheck:SetValue(SS_glTFExport.gltf_exportGLB_)
        self.gltf_exportGLTFCheck:SetValue(SS_glTFExport.gltf_exportGLTF_)

        self.gltf_FBFCheck:SetValue(SS_glTFExport.gltf_FBF_)
        self.gltf_FBFStepInput:SetValue(SS_glTFExport.gltf_FBFStep_)
        self.gltf_gridDensityInput:SetValue(SS_glTFExport.gltf_gridDensity_)

        self.gltf_renderMenu:UncheckAll()
        self.gltf_renderMenu:SetChecked(self.GLTF_RERENDER_ + SS_glTFExport.gltf_renderid_, true)
        self.gltf_renderMenuPopup:Redraw()

        self.gltf_scaleInput:SetValue(SS_glTFExport.gltf_scale_)
        self.gltf_zOffsetInput:SetValue(SS_glTFExport.gltf_zOffset_)

        self.gltf_fileNameText:SetValue(SS_glTFExport.gltf_fileName_)

        self.gltf_pathMenu:UncheckAll()
        self.gltf_pathMenu:SetChecked(self.GLTF_PATH_SAMEAS_ + SS_glTFExport.gltf_pathChecked_, true)
        self.gltf_pathMenu:SetEnabled(self.GLTF_PATH_DEL, SS_glTFExport.gltf_pathChecked > self.GLTF_PATH_SAMEAS_ID)
        self.gltf_pathMenuPopup:Redraw()

        -- enab/disab
        self.gltf_FBFStepInput:Enable(self.gltf_FBFCheck:Value())

    elseif msg >= self.GLTF_PATH_SAMEAS_ and msg < self.GLTF_PATH_MAX_ then
        SS_glTFExport.gltf_pathChecked = msg - self.GLTF_PATH_SAMEAS_
        self.gltf_pathMenu:SetEnabled(self.GLTF_PATH_DEL, SS_glTFExport.gltf_pathChecked > self.GLTF_PATH_SAMEAS_ID)
    end
end

function SS_glTFExportDialog:OnOK(moho)
    SS_glTFExport.gltf_exportGLB = self.gltf_exportGLBCheck:Value()
    SS_glTFExport.gltf_exportGLTF = self.gltf_exportGLTFCheck:Value()
    SS_glTFExport.gltf_FBF = self.gltf_FBFCheck:Value()
    SS_glTFExport.gltf_FBFStep = self.gltf_FBFStepInput:Value()
    SS_glTFExport.gltf_gridDensity = self.gltf_gridDensityInput:Value()
    SS_glTFExport.gltf_renderid = self.gltf_renderMenu:FirstCheckedMsg() - self.GLTF_RERENDER_
    SS_glTFExport.gltf_render = SS_glTFExport.RE_RENDER[SS_glTFExport.gltf_renderid]
    if tn(SS_glTFExport.gltf_render) and tn(SS_glTFExport.gltf_render) < 0 then
        SS_glTFExport.gltf_render = math.abs(SS_glTFExport.gltf_render + 0)
        SS_glTFExport.gltf_renderid = SS_glTFExport.gltf_renderid_ -- reset to default
    end
    SS_glTFExport.gltf_scale = self.gltf_scaleInput:Value() / 100
    SS_glTFExport.gltf_zOffset = self.gltf_zOffsetInput:Value()
    SS_glTFExport.gltf_flipZOrder = self.gltf_flipZOrderCheck:Value()
    SS_glTFExport.Z_OFFSET = SS_glTFExport.gltf_zOffset * SS_glTFExport.Z_OFFSETTER
    SS_glTFExport.gltf_fileName = self.gltf_fileNameText:Value()
    SS_glTFExport.gltf_pathChecked = self.gltf_pathMenu:FirstCheckedMsg() - self.GLTF_PATH_SAMEAS_
    SS_glTFExport.gltf_comment = self.gltf_commentText:Value()
    SS_glTFExport.gltf_copyright = self.gltf_copyrightText:Value()
    if (SS_glTFExport.gltf_pathChecked == self.GLTF_PATH_SAMEAS_ID) then
        SS_glTFExport.gltf_folderPath = SS_glTFExport.gltf_folderPath_
    else
        SS_glTFExport.gltf_folderPath = SS_glTFExport.gltf_pathList[SS_glTFExport.gltf_pathChecked] .. "/"
    end
    if not hasLogOption then
        SS_glTFExport.gltf_logLevel = SS_glTFExport.LOG_LEVEL_NONE 
    else
        SS_glTFExport.gltf_logLevel = self.gltf_logLevelMenu:FirstCheckedMsg() - self.GLTF_LOGLEVELS_
    end
end