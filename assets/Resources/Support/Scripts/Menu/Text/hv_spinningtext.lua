-- #####################################################
-- Spinning Text - Menu or Button script
-- v1.2
-- Created by Vernon Zehr
-- (c)2012 HubuMedia, LLC
-- vern@hubumedia.com
-- 
-- **************************************************
-- INSTALLATION:
-- **************************************************
-- MENU SCRIPT INSTALLATION:
-- **************************************************
-- To use as a Menu Script in Moho, copy this
-- script to the scripts/menu folder of your Moho Installation:

-- /Anime Studio Pro 8/scripts/menu/
-- **************************************************
-- BUTTON TOOL INSTALLATION:
-- **************************************************
-- To use as a Button script in Moho
-- Copy this script to the /scripts/tool/ folder of your Moho Installation:

-- /Anime Studio Pro 8/scripts/tool/
-- /Anime Studio Debut 8/scripts/tool/

-- Then open the file "_tool_list.txt" located in the /scripts/tool/ folder
-- in a plain text editor such as Notepad or TextEdit.

-- Add the following line to this file. This line can be added under
-- the Draw section or anywhere else in the file you prefer:
-- (only copy and paste the single line between the comment brackets)

--[[
button	HV_SpinningText		...
--]]

-- Re-launch Moho and you will see a new button added
-- to the tool panel in Moho. This button will have a
-- "?" icon since no button icon has been created yet for this script.

-- **************************************************
-- DESCRIPTION and INSTRUCTIONS FOR USE:
-- **************************************************

-- This script creates animated titling effects based on letter shapes in
-- a vector layer created using the Moho text tool. It is not
-- limited to letter or text shapes and can work on any vector layer that
-- contains multiple separate vector shapes similar to shapes created
-- using the text tool. The shapes must be separate vectors and not "connected".
-- 
-- The script pop-up window contains thorough documentation and animation
-- presets to get started.

-- A text layer must be created first before running this script. When
-- creating the text make sure that "Create one shape" is UNCHECKED.

-- #####################################################


-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "HV_SpinningText"

-- **************************************************
-- General information about this script
-- **************************************************


HV_SpinningText = {}

function HV_SpinningText:Name()
	return "Spinning Text"
end

function HV_SpinningText:Version()
	return "1.0"
end

function HV_SpinningText:Description()
	return "Break apart text into layers and animate each layer to create interesting title sequences"
end

function HV_SpinningText:Creator()
	return "HubuMedia, LLC"
end

function HV_SpinningText:UILabel()
	return "Spinning Text v" .. HV_SpinningText:Version()
end

-- **************************************************
-- Recurring values
-- **************************************************
HV_SpinningText.Anim3D = true
HV_SpinningText.Anim2D = false
HV_SpinningText.FollPath = false
HV_SpinningText.ScaleMiddle = false
HV_SpinningText.RevKeys = false
HV_SpinningText.LRotationLabel = true
HV_SpinningText.LTranslationLabel = true
HV_SpinningText.SoffsetLabel = false
HV_SpinningText.CenterOffsetLabel = false
HV_SpinningText.ScaleOffsetLabel = true
HV_SpinningText.OpacityOffsetLabel = true
HV_SpinningText.OpValue1 = 0
HV_SpinningText.OpValue2 = 0

HV_SpinningText.AnimLength = 0
HV_SpinningText.PercEnd = 15
HV_SpinningText.FrameOffset = 0
HV_SpinningText.ScaleOffset = 100
HV_SpinningText.OpacityOffset = 0
HV_SpinningText.LTranslationX = 0
HV_SpinningText.LTranslationY = 0
HV_SpinningText.LTranslationZ = 0

HV_SpinningText.OX = 0
HV_SpinningText.OY = 0

HV_SpinningText.LRotationX = 0
HV_SpinningText.LRotationY = 0
HV_SpinningText.LRotationZ = 0

HV_SpinningText.TotalLayersValue = "0"
SCount = "0"

HV_SpinningText.RRan = 15

local tBox1 = 50
local tBox2 = 70
local pPad1 = 3
local pPad2 = 3
local pPad3 = 5
local lLeng1 = 90
local lLeng2 = 0

local HV_SpinningTextDialog = {}
local HV_SpinningTextReslt = {}

function HV_SpinningTextReslt:new(moho)
	local d = LM.GUI.SimpleDialog(messageTitle, HV_SpinningTextReslt)
	local l = d:GetLayout()
	l:PushV(LM.GUI.ALIGN_LEFT, 0)
	l:Indent(10)
	for index,value in ipairs(MESSAGE) do
		l:AddChild(LM.GUI.StaticText(value), LM.GUI.ALIGN_LEFT)
	end
	l:Pop()
	return d
end

function HV_SpinningTextDialog:new(moho)
	local d = LM.GUI.SimpleDialog("Spinning Text", HV_SpinningTextDialog)
	local l = d:GetLayout()
	d.moho = moho
	l:PushV(LM.GUI.ALIGN_LEFT, pPad1)
		l:PushH(LM.GUI.ALIGN_LEFT, 0)
			d.Anim3D = LM.GUI.RadioButton("3D", 50)
			l:AddChild(d.Anim3D, LM.GUI.ALIGN_LEFT)
			d.Anim2D = LM.GUI.RadioButton("2D", 50)
			l:AddChild(d.Anim2D, LM.GUI.ALIGN_LEFT)
			
			d.RevKeys = LM.GUI.CheckBox("Reverse", 0)
			l:AddChild(d.RevKeys, LM.GUI.ALIGN_LEFT)
			d.RanKeys = LM.GUI.CheckBox("Random", 0)
			l:AddChild(d.RanKeys, LM.GUI.ALIGN_LEFT)
			
		l:Pop()

		l:PushH(LM.GUI.ALIGN_LEFT, pPad1) 			-- horiz top section
			l:PushV(LM.GUI.ALIGN_LEFT, pPad1) 		-- vert titles
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)
					d.AnimLengthLabel = LM.GUI.StaticText("Length")
					l:AddChild(d.AnimLengthLabel)
				l:Pop()
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)	
					d.FrameOffsetLabel = LM.GUI.StaticText("Overlap")
					l:AddChild(d.FrameOffsetLabel)
				l:Pop()
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)	
					d.OpacityOffsetLabel = LM.GUI.CheckBox("Opacity", 50)
					l:AddChild(d.OpacityOffsetLabel)
				l:Pop()
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)	
					d.ScaleOffsetLabel = LM.GUI.CheckBox("Scale", 50)
					l:AddChild(d.ScaleOffsetLabel)
				l:Pop()
			l:Pop()						 		-- vert titles
			
			l:PushV(LM.GUI.ALIGN_LEFT, pPad1) 	-- vert values
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)
					d.AnimLength = LM.GUI.TextControl(40, '', 0, 1)
					l:AddChild(d.AnimLength)
					d.FollPath = LM.GUI.CheckBox("Follow Path", 0)
					l:AddChild(d.FollPath, LM.GUI.ALIGN_LEFT)
					d.PercEndLabel = LM.GUI.StaticText("  Path Offset:")
					l:AddChild(d.PercEndLabel)
					d.PercEnd = LM.GUI.TextControl(40, '15', 0, 1)
					l:AddChild(d.PercEnd, LM.GUI.ALIGN_LEFT)
--					d.PercEndLabel = LM.GUI.StaticText("%")
--					l:AddChild(d.PercEndLabel)
				l:Pop()
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)	
					d.FrameOffset = LM.GUI.TextControl(40, '', 0, 1)
					l:AddChild(d.FrameOffset)
				l:Pop()
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)
					d.OpacityOffset = LM.GUI.TextControl(40, '', 0, 2)
					l:AddChild(d.OpacityOffset)
					
					d.OpValue2Label = LM.GUI.StaticText("  Start:")
					l:AddChild(d.OpValue2Label)
					
					d.OpValue2 = LM.GUI.TextControl(40, '', 0, 2)
					l:AddChild(d.OpValue2)
					
					d.OpValue1Label = LM.GUI.StaticText("  Frames:")
					l:AddChild(d.OpValue1Label)
					
					d.OpValue1 = LM.GUI.TextControl(40, '', 0, 2)
					l:AddChild(d.OpValue1)
				l:Pop()
				l:PushH(LM.GUI.ALIGN_LEFT, pPad1)
					d.ScaleOffset = LM.GUI.TextControl(40, '', 0, 2)
					l:AddChild(d.ScaleOffset)
					d.tSpace = LM.GUI.DynamicText("", 5)
					l:AddChild(d.tSpace)
					d.ScaleMiddle = LM.GUI.CheckBox("Scale Middle", 0)
					l:AddChild(d.ScaleMiddle, LM.GUI.ALIGN_LEFT)
				l:Pop()
			l:Pop()
		l:Pop()
		
		l:PushV(LM.GUI.ALIGN_LEFT, pPad2)
			l:AddPadding(pPad3)
			d.myDivider = LM.GUI.Divider(false)
			l:AddChild(d.myDivider, LM.GUI.ALIGN_FILL)
			
			l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
				l:PushV(LM.GUI.ALIGN_LEFT, pPad2)
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.LRotationLabel = LM.GUI.CheckBox("Rotation", 50)
						l:AddChild(d.LRotationLabel)
					l:Pop()
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.RXLabel = LM.GUI.StaticText("x:")
						l:AddChild(d.RXLabel)
						d.LRotationX = LM.GUI.TextControl(tBox2, '', 0, 2)
						l:AddChild(d.LRotationX)
					l:Pop()
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.RYLabel = LM.GUI.StaticText("y:")
						l:AddChild(d.RYLabel)
						d.LRotationY = LM.GUI.TextControl(tBox2, '', 0, 2)
						l:AddChild(d.LRotationY)
					l:Pop()
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.RZLabel = LM.GUI.StaticText("z:")
						l:AddChild(d.RZLabel)
						d.LRotationZ = LM.GUI.TextControl(tBox2, '', 0, 2)
						l:AddChild(d.LRotationZ)
					l:Pop()
					l:PushH(LM.GUI.ALIGN_LEFT, 0)
						d.RRanLabel1 = LM.GUI.StaticText("Variation")
						l:AddChild(d.RRanLabel1)
						d.RRan = LM.GUI.TextControl(25, '', 0, 2)
						l:AddChild(d.RRan)
						d.RRanLabel3 = LM.GUI.StaticText(" %")
						l:AddChild(d.RRanLabel3)
					l:Pop()
				l:Pop()
				
			d.myDivider = LM.GUI.Divider(true)
			l:AddChild(d.myDivider, LM.GUI.ALIGN_FILL)
	
				l:PushV(LM.GUI.ALIGN_LEFT, pPad2)
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.LTranslationLabel = LM.GUI.CheckBox("Translation    ", 50)
						l:AddChild(d.LTranslationLabel)
					l:Pop()
						
					l:PushV(LM.GUI.ALIGN_LEFT, pPad2)
						l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
							d.TXLabel = LM.GUI.StaticText("x:")
							l:AddChild(d.TXLabel)
							d.LTranslationX = LM.GUI.TextControl(tBox2, '', 0, 2)
							l:AddChild(d.LTranslationX)
						l:Pop()
						l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
							d.TYLabel = LM.GUI.StaticText("y:")
							l:AddChild(d.TYLabel)
							d.LTranslationY = LM.GUI.TextControl(tBox2, '', 0, 2)
							l:AddChild(d.LTranslationY)
						l:Pop()
						l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
							d.TZLabel = LM.GUI.StaticText("z:")
							l:AddChild(d.TZLabel)
							d.LTranslationZ = LM.GUI.TextControl(tBox2, '', 0, 2)
							l:AddChild(d.LTranslationZ)
						l:Pop()
							d.SoffsetLabel = LM.GUI.CheckBox("Don't Offset start", 50)
							l:AddChild(d.SoffsetLabel)

					l:Pop()
				l:Pop()
				
			d.myDivider = LM.GUI.Divider(true)
			l:AddChild(d.myDivider, LM.GUI.ALIGN_FILL)
						
				l:PushV(LM.GUI.ALIGN_LEFT, pPad2)
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.CenterOffsetLabel = LM.GUI.CheckBox("Pivot Offset", 50)
						l:AddChild(d.CenterOffsetLabel)
					l:Pop()
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.OXLabel = LM.GUI.StaticText("x:")
						l:AddChild(d.OXLabel)
						d.OX = LM.GUI.TextControl(tBox2, '', 0, 2)
						l:AddChild(d.OX)
					l:Pop()
					l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
						d.OYLabel = LM.GUI.StaticText("y:")
						l:AddChild(d.OYLabel)
						d.OY = LM.GUI.TextControl(tBox2, '', 0, 2)
						l:AddChild(d.OY)
					l:Pop()
				l:Pop()
			l:Pop()
		l:Pop()
			l:AddPadding(pPad3)
			d.myDivider = LM.GUI.Divider(false)
			l:AddChild(d.myDivider, LM.GUI.ALIGN_FILL)
		
		l:PushH(LM.GUI.ALIGN_LEFT, 0)
			d.InstructionsLabel = LM.GUI.StaticText("Presets")
			l:AddChild(d.InstructionsLabel)
		l:Pop()
		
		l:PushH(LM.GUI.ALIGN_LEFT, 0)
			d.PresetsMenu = LM.GUI.Menu("Presets")
			d.PresetsMenu:AddItem("Choose a preset", 0, 33)
			d.PresetsMenu:AddItem("Swirly Spiral in", 0, 34)
			d.PresetsMenu:AddItem("Blow Away", 0, 35)
			d.PresetsMenu:AddItem("Spiral in Right", 0, 36)
			d.PresetsMenu:AddItem("Z Zoom out", 0, 37)
			d.PresetsMenu:AddItem("Bubbles Out", 0, 38)
			d.PresetsMenu:AddItem("Rain Down", 0, 39)
			d.PresetsMenu:SetChecked(33, true)
			d.PresetsPopup = LM.GUI.PopupMenu(200, true)
			d.PresetsPopup:SetMenu(d.PresetsMenu)
			l:AddChild(d.PresetsPopup)
		l:Pop()
--------------------------------------
			l:AddPadding(pPad3)
			d.myDivider = LM.GUI.Divider(false)
			l:AddChild(d.myDivider, LM.GUI.ALIGN_FILL)
		
		l:PushH(LM.GUI.ALIGN_LEFT, 0)
			d.InstructionsLabel = LM.GUI.StaticText("Instructions")
			l:AddChild(d.InstructionsLabel)
		l:Pop()
		
		l:PushH(LM.GUI.ALIGN_LEFT, 0)
			d.instructionsMenu = LM.GUI.Menu("Instructions")
			d.instructionsMenu:AddItem("Choose an item", 0, 25)
			d.instructionsMenu:AddItem("Overview", 0, 66)
			d.instructionsMenu:AddItem("2D | 3D", 0, 26)
			d.instructionsMenu:AddItem("Follow Path", 0, 27)
			d.instructionsMenu:AddItem("Path Offset", 0, 28)
			d.instructionsMenu:AddItem("Animation Length", 0, 29)
			d.instructionsMenu:AddItem("Opacity", 0, 30)
			d.instructionsMenu:AddItem("Scale | Scale Middle", 0, 31)
			d.instructionsMenu:AddItem("Origin Offset", 0, 32)
			d.instructionsMenu:AddItem("Don't Offset Start", 0, 65)
			d.instructionsMenu:SetChecked(25, true)
			d.instructionsPopup = LM.GUI.PopupMenu(200, true)
			d.instructionsPopup:SetMenu(d.instructionsMenu)
			l:AddChild(d.instructionsPopup)
		l:Pop()
-------------------------------		
		l:PushV(LM.GUI.ALIGN_LEFT, pPad2)
		l:PushH(LM.GUI.ALIGN_LEFT, pPad2)
			d.TotalLayers = LM.GUI.StaticText("Total Animation Length: ")
			l:AddChild(d.TotalLayers)		
			SCount =  moho:Mesh():CountShapes()
			d.TotalLayersValue = LM.GUI.DynamicText(SCount, 100)
			l:AddChild(d.TotalLayersValue)		
		l:Pop()
		l:AddPadding(10)
                
	return d
end

function HV_SpinningTextDialog:UpdateWidgets()
	self.LRotationLabel:SetValue(HV_SpinningText.LRotationLabel)
	self.LTranslationLabel:SetValue(HV_SpinningText.LTranslationLabel)
	self.SoffsetLabel:SetValue(HV_SpinningText.SoffsetLabel)
	self.CenterOffsetLabel:SetValue(HV_SpinningText.CenterOffsetLabel)
	self.ScaleOffsetLabel:SetValue(HV_SpinningText.ScaleOffsetLabel)	
	self.OpacityOffsetLabel:SetValue(HV_SpinningText.OpacityOffsetLabel)
	self.Anim3D:SetValue(HV_SpinningText.Anim3D)
	self.Anim2D:SetValue(HV_SpinningText.Anim2D)
	self.AnimLength:SetValue(HV_SpinningText.AnimLength)
	self.PercEnd:SetValue(HV_SpinningText.PercEnd)
	self.RRan:SetValue(HV_SpinningText.RRan)
	self.FrameOffset:SetValue(HV_SpinningText.FrameOffset)
	self.OpacityOffset:SetValue(HV_SpinningText.OpacityOffset)
	self.OpValue1:SetValue(HV_SpinningText.OpValue1)
	self.OpValue2:SetValue(HV_SpinningText.OpValue2)

	self.FollPath:SetValue(HV_SpinningText.FollPath)
	self.ScaleMiddle:SetValue(HV_SpinningText.ScaleMiddle)
	self.RevKeys:SetValue(HV_SpinningText.RevKeys)
	self.RanKeys:SetValue(HV_SpinningText.RanKeys)
	
	self.OX:SetValue(HV_SpinningText.OX)
	self.OY:SetValue(HV_SpinningText.OY)
	
	self.ScaleOffset:SetValue(HV_SpinningText.ScaleOffset)	
	self.LTranslationX:SetValue(HV_SpinningText.LTranslationX)
	self.LTranslationY:SetValue(HV_SpinningText.LTranslationY)
	self.LTranslationZ:SetValue(HV_SpinningText.LTranslationZ)
	self.LRotationX:SetValue(HV_SpinningText.LRotationX)
	self.LRotationY:SetValue(HV_SpinningText.LRotationY)
	self.LRotationZ:SetValue(HV_SpinningText.LRotationZ)

	self.TotalLayersValue:SetValue(SCount..'')

---------
	if( self.OpacityOffsetLabel:Value() == true ) then
		self.OpacityOffset:Enable(true)
		self.OpValue1:Enable(true)
		self.OpValue2:Enable(true)
	end
	
	if( self.ScaleOffsetLabel:Value() == true ) then
		self.ScaleOffset:Enable(true)
		self.ScaleMiddle:Enable(true)
	end
	
		if( self.LRotationLabel:Value() == true ) then
			if (self.Anim3D:Value() == true) then
				self.LRotationX:Enable(true)
				self.LRotationY:Enable(true)
				self.LRotationZ:Enable(true)
			elseif (self.Anim2D:Value() == true) then
				self.LRotationX:Enable(false)
				self.LRotationY:Enable(false)
				self.LRotationZ:Enable(true)
			end
			self.RRan:Enable(true)
		end
		if( self.LRotationLabel:Value() == false ) then
			self.LRotationX:Enable(false)
			self.LRotationY:Enable(false)
			self.LRotationZ:Enable(false)
			self.RRan:Enable(false)
		end
		if( self.LTranslationLabel:Value() == true ) then
			if (self.Anim3D:Value() == true) then
				self.LTranslationX:Enable(true)
				self.LTranslationY:Enable(true)
				self.LTranslationZ:Enable(true)
			elseif (self.Anim2D:Value() == true) then
				self.LTranslationX:Enable(true)
				self.LTranslationY:Enable(true)
				self.LTranslationZ:Enable(false)
			end
		end
		if( self.LTranslationLabel:Value() == false ) then
			self.LTranslationX:Enable(false)
			self.LTranslationY:Enable(false)
			self.LTranslationZ:Enable(false)
		end
	
		if( self.CenterOffsetLabel:Value() == true ) then
			self.OX:Enable(true)
			self.OY:Enable(true)
		end
		
		if( self.CenterOffsetLabel:Value() == false ) then
			self.OX:Enable(false)
			self.OY:Enable(false)
		end
	
	if( self.OpacityOffsetLabel:Value() == false ) then
		self.OpacityOffset:Enable(false)
		self.OpValue1:Enable(false)
		self.OpValue2:Enable(false)
	end
	
	if( self.ScaleOffsetLabel:Value() == false ) then
		self.ScaleOffset:Enable(false)
		self.ScaleMiddle:Enable(false)
	end
	
	if( self.LRotationLabel:Value() == false ) then
		self.LRotationX:Enable(false)
		self.LRotationY:Enable(false)
		self.LRotationZ:Enable(false)
		self.RRan:Enable(false)
	end
	
	if( self.LTranslationLabel:Value() == false ) then
		self.LTranslationX:Enable(false)
		self.LTranslationY:Enable(false)
		self.LTranslationZ:Enable(false)
	
	end
end

function HV_SpinningTextDialog:OnValidate()
---

end

function HV_SpinningTextDialog:OnOK()
	HV_SpinningText.LRotationLabel = self.LRotationLabel:Value()
	HV_SpinningText.LTranslationLabel = self.LTranslationLabel:Value()
	HV_SpinningText.SoffsetLabel = self.SoffsetLabel:Value()
	HV_SpinningText.CenterOffsetLabel = self.CenterOffsetLabel:Value()
	HV_SpinningText.ScaleOffsetLabel = self.ScaleOffsetLabel:Value()
	HV_SpinningText.ScaleOffset = self.ScaleOffset:Value()
	HV_SpinningText.ScaleMiddle = self.ScaleMiddle:Value()
	HV_SpinningText.Anim3D = self.Anim3D:Value()
	HV_SpinningText.Anim2D = self.Anim2D:Value()
	HV_SpinningText.AnimLength = self.AnimLength:Value()
	HV_SpinningText.RRan = self.RRan:Value()
	HV_SpinningText.PercEnd = self.PercEnd:Value()
	HV_SpinningText.FrameOffset = self.FrameOffset:Value()
	HV_SpinningText.OpacityOffset = self.OpacityOffset:Value()
	HV_SpinningText.OpValue1 = self.OpValue1:Value()
	HV_SpinningText.OpValue2 = self.OpValue2:Value()
	
	HV_SpinningText.OpacityOffsetLabel = self.OpacityOffsetLabel:Value()
	HV_SpinningText.FollPath = self.FollPath:Value()
	HV_SpinningText.RevKeys = self.RevKeys:Value()
	HV_SpinningText.RanKeys = self.RanKeys:Value()
	
	HV_SpinningText.OX = self.OX:Value()
	HV_SpinningText.OY = self.OY:Value()
	
	HV_SpinningText.LTranslationX = self.LTranslationX:Value()
	HV_SpinningText.LTranslationY = self.LTranslationY:Value()
	HV_SpinningText.LTranslationZ = self.LTranslationZ:Value()
	HV_SpinningText.LRotationX = self.LRotationX:Value()
	HV_SpinningText.LRotationY = self.LRotationY:Value()
	HV_SpinningText.LRotationZ = self.LRotationZ:Value()

	HV_SpinningText.TotalLayersValue = SCount .. ''
	

end

function HV_SpinningTextDialog:HandleMessage(msg)
	if(self.FrameOffset:Value() ~= "") then
		if(SCount ~= "") then
			self.TotalLayersValue:SetValue(self.FrameOffset:Value()*SCount+self.AnimLength:Value())
		end
	end
-----------------------
	if (msg == 66) then
		messageTitle = "Overview"
		MESSAGE = {}
		 MESSAGE[1] = 'This menu script can create interesting'
		 MESSAGE[2] = 'title effects by offsetting and repeating'
		 MESSAGE[3] = 'position, scale and opacity settings of'
		 MESSAGE[4] = 'letter shapes created with the Text tool.'
		 MESSAGE[5] = ''
		 MESSAGE[6] = 'Be sure to save the file before running the'
		 MESSAGE[7] = 'script so you can revert the file if needed.'
		 MESSAGE[8] = ''
		 MESSAGE[9] = 'Use the prests menu for examples of how the'
		 MESSAGE[10] = 'script works and the different settings.'
		 MESSAGE[11] = ''
		 MESSAGE[12] = 'After running the script, the original text'
		 MESSAGE[13] = 'layer is left intact and will be the last layer'
		 MESSAGE[14] = 'after the newly created layers from the letter shapes.'
		 MESSAGE[15] = 'To try different effects, you can select all of'
		 MESSAGE[16] = 'the letter shape layers and delete them or'
		 MESSAGE[17] = 'reopen the file without saving.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 26) then
		messageTitle = "2D | 3D"
		MESSAGE = {}
		 MESSAGE[1] = 'Choose 2D or 3D for animation. '
		 MESSAGE[2] = '2D animates layer position on the X and Y axes'
		 MESSAGE[3] = 'and rotation on the Z axis only.'
		 MESSAGE[4] = '3D will allow animation on all three axes.'
		 MESSAGE[5] = '2d option is useful if the original layer is'
		 MESSAGE[6] = 'positioned in the z-axis and you don\'t want'
		 MESSAGE[7] = 'to animate that value. Using 3D option and setting'
		 MESSAGE[8] = 'z-axis translation or rotation to 0 will change'
		 MESSAGE[9] = 'the original value to 0.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 27) then
		messageTitle = "Follow Path"
		MESSAGE = {}
		 MESSAGE[1] = 'The benefit of using the Follow Path option is total control of the '
		 MESSAGE[2] = 'motion of each layer before and after the script is run. Without'
		 MESSAGE[3] = 'Follow Path, the created layers would need to be deleted or the '
		 MESSAGE[4] = 'file reverted to the last saved version and running the script '
		 MESSAGE[5] = 'again with different settings to change the animation. Follow Path'
		 MESSAGE[6] = 'allows you to edit the motion after running the script.'
		 MESSAGE[7] = ''
		 MESSAGE[8] = 'To use the Follow Path option, set the follow path value to 0% '
		 MESSAGE[9] = 'at frame 0 of the original layer before running this script. '
		MESSAGE[10] = 'The end point of the path used will be the final center position '
		MESSAGE[11] = 'of the completed animation. You can set the follow path to 100% '
		MESSAGE[12] = 'and adjust the path to determine the final position before running'
		MESSAGE[13] = 'the script or simply edit the path after running the script to '
		MESSAGE[14] = 'adjust or change the Animation.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 28) then
		messageTitle = "Path Offset"
		MESSAGE = {}
		 MESSAGE[1] = 'Path Offset is used with the Follow Path option to prevent movement '
		 MESSAGE[2] = 'of the layer away from the path during animation. Usually you would '
		 MESSAGE[3] = 'want each layer to follow tightly along the path. This can cause'
		 MESSAGE[4] = 'an unwanted abrupt transition at the end of the layer animation.'
		 MESSAGE[5] = ''
		 MESSAGE[6] = 'With the Follow Path option selected, layer motion is controlled '
		 MESSAGE[7] = 'by the follow path percentage (0%-100%) instead of layer translation '
		 MESSAGE[8] = 'Since each layer has a different final position, the "Path Offset" '
		 MESSAGE[9] = 'field is used to "soften" or smooth the transition from the path '
		MESSAGE[10] = 'animation to the final layer position. This eliminates layer '
		MESSAGE[11] = '"drifting" from the path and creates a smooth transition from the '
		MESSAGE[12] = 'path to the final location. The Path Offset is the number of frames. '
		MESSAGE[13] = ''
		MESSAGE[14] = 'Experiment with this value to get a smooth transition at the end'
		MESSAGE[15] = 'and minimize drifting from the path.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 29) then
		messageTitle = "Animation Length"
		MESSAGE = {}
		 MESSAGE[1] = 'Animation Length defines the length of each layer\'s sequence length and does '
		 MESSAGE[2] = 'not define the ENTIRE animation length. The final animation length is based on'
		 MESSAGE[3] = 'the following equation:'
		 MESSAGE[4] = ''
		 MESSAGE[5] = 'Length - Overlap x the number of shapes in the original layer.'
		 MESSAGE[6] = '(Each shape of the source layer will become a new layer in the document.)'
		 MESSAGE[7] = ''
		 MESSAGE[8] = 'The Animation Overlap is the delay or overlap in frames, between the start '
		 MESSAGE[9] = 'of each layer\'s animated sequence. This overlap will define the "spacing" '
		MESSAGE[10] = 'or offset of the start frame for each layer during the animation.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 30) then
		messageTitle = "Opacity Value | Start and Length"
		MESSAGE = {}
		MESSAGE[1] = 'The 3 opacity fields determine the starting value (or ending '
		MESSAGE[2] = 'if reversed is checked) and the start and length of the opacity '
		MESSAGE[3] = 'fade for each layer. For example these settings:'
		MESSAGE[4] = 'Opacity:0 Start:10 Length:5 '
		MESSAGE[5] = 'will key each layer 0% opacity 10 frames the start and 100% 5 '
		MESSAGE[6] = 'frames later, creating a 5 frame fade. Starting '
		MESSAGE[7] = 'and end values are relative to each layer based on the Animation '
		MESSAGE[8] = 'Length value not the final length of the created animation.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 31) then
		messageTitle = "Scale | Scale Middle"
		MESSAGE = {}
		MESSAGE[1] = 'Checking the scale option and setting a scale percentage will '
		MESSAGE[2] = 'animate the scale of each layer from the original frame 0 source '
		MESSAGE[3] = 'layer scale percentage to the value set in the field. '
		MESSAGE[4] = ''
		MESSAGE[5] = 'The "Scale Middle" option will set the scale key frame at the'
		MESSAGE[6] = 'middle frame of the animation instead of at the start.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 32) then
		messageTitle = "Origin Offset"
		MESSAGE = {}
		MESSAGE[1] = 'Origin offset will move the layer origin point so that rotations are not centerd'
		MESSAGE[2] = 'on the layers point group center. If left at zero all rotations will be centered.'
		MESSAGE[3] = 'around the layers points center. By offsetting the origin this will create more '
		MESSAGE[4] = 'extreme rotations when not using the "Follow Path" option.'
		MESSAGE[5] = ' '
		MESSAGE[6] = 'This value is best used WITHOUT the "Follow Path" option checked'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 65) then
		messageTitle = "Don't Offset Start"
		MESSAGE = {}
		MESSAGE[1] = 'When checked this will not offset all layers to the same location.'
		MESSAGE[2] = 'Each layer will be offset to the exact amount of the translation value.'
		MESSAGE[3] = ''
		MESSAGE[4] = 'When this is checked all layers start at the same location.'
		HV_SpinningTextReslt:new(moho):DoModal()
	end
	if (msg == 34) then
		self.LRotationLabel:SetValue(true)
		self.LTranslationLabel:SetValue(true)
		self.CenterOffsetLabel:SetValue(true)
		self.ScaleOffsetLabel:SetValue(true)	
		self.OpacityOffsetLabel:SetValue(true)
		self.Anim3D:SetValue(true)
		self.Anim2D:SetValue(false)
		self.AnimLength:SetValue(100)
		self.PercEnd:SetValue(0)
		self.RRan:SetValue(15)
		self.FrameOffset:SetValue(3)
		self.OpacityOffset:SetValue(0)
		self.OpValue1:SetValue(25)
		self.OpValue2:SetValue(10)
	
		self.FollPath:SetValue(false)
		self.ScaleMiddle:SetValue(true)
		self.RevKeys:SetValue(false)
		self.RanKeys:SetValue(false)
		
		self.OX:SetValue(.175)
		self.OY:SetValue(.175)
		
		self.ScaleOffset:SetValue(300)	
		self.LTranslationX:SetValue(3)
		self.LTranslationY:SetValue(-1)
		self.LTranslationZ:SetValue(0)
		self.SoffsetLabel:SetValue(false)
		self.LRotationX:SetValue(600)
		self.LRotationY:SetValue(600)
		self.LRotationZ:SetValue(600)
	end
	if (msg == 35) then
		self.LRotationLabel:SetValue(true)
		self.LTranslationLabel:SetValue(true)
		self.CenterOffsetLabel:SetValue(true)
		self.ScaleOffsetLabel:SetValue(true)	
		self.OpacityOffsetLabel:SetValue(true)
		self.Anim3D:SetValue(true)
		self.Anim2D:SetValue(false)
		self.AnimLength:SetValue(100)
		self.PercEnd:SetValue(45)
		self.RRan:SetValue(15)
		self.FrameOffset:SetValue(2)
		self.OpacityOffset:SetValue(0)
		self.OpValue1:SetValue(40)
		self.OpValue2:SetValue(25)
	
		self.FollPath:SetValue(false)
		self.ScaleMiddle:SetValue(true)
		self.RevKeys:SetValue(true)
		self.RanKeys:SetValue(true)
		
		self.OX:SetValue(.175)
		self.OY:SetValue(.175)
		
		self.ScaleOffset:SetValue(300)	
		self.LTranslationX:SetValue(3)
		self.LTranslationY:SetValue(-1)
		self.LTranslationZ:SetValue(0)
		self.SoffsetLabel:SetValue(true)
		self.LRotationX:SetValue(700)
		self.LRotationY:SetValue(800)
		self.LRotationZ:SetValue(600)
	end
	if (msg == 36) then
		self.LRotationLabel:SetValue(true)
		self.LTranslationLabel:SetValue(true)
		self.CenterOffsetLabel:SetValue(true)
		self.ScaleOffsetLabel:SetValue(true)	
		self.OpacityOffsetLabel:SetValue(true)
		self.Anim3D:SetValue(true)
		self.Anim2D:SetValue(false)
		self.AnimLength:SetValue(100)
		self.PercEnd:SetValue(45)
		self.RRan:SetValue(0)
		self.FrameOffset:SetValue(4)
		self.OpacityOffset:SetValue(0)
		self.OpValue1:SetValue(25)
		self.OpValue2:SetValue(10)
	
		self.FollPath:SetValue(false)
		self.ScaleMiddle:SetValue(true)
		self.RevKeys:SetValue(false)
		self.RanKeys:SetValue(false)
		
		self.OX:SetValue(.25)
		self.OY:SetValue(.25)
		
		self.ScaleOffset:SetValue(300)	
		self.LTranslationX:SetValue(3)
		self.LTranslationY:SetValue(0)
		self.LTranslationZ:SetValue(0)
		self.SoffsetLabel:SetValue(false)
		self.LRotationX:SetValue(175)
		self.LRotationY:SetValue(175)
		self.LRotationZ:SetValue(175)
	end
	if (msg == 37) then
		self.LRotationLabel:SetValue(false)
		self.LTranslationLabel:SetValue(true)
		self.CenterOffsetLabel:SetValue(false)
		self.ScaleOffsetLabel:SetValue(true)	
		self.OpacityOffsetLabel:SetValue(true)
		self.Anim3D:SetValue(true)
		self.Anim2D:SetValue(false)
		self.AnimLength:SetValue(30)
		self.PercEnd:SetValue(0)
		self.RRan:SetValue(0)
		self.FrameOffset:SetValue(1)
		self.OpacityOffset:SetValue(0)
		self.OpValue1:SetValue(6)
		self.OpValue2:SetValue(8)
	
		self.FollPath:SetValue(false)
		self.ScaleMiddle:SetValue(false)
		self.RevKeys:SetValue(true)
		self.RanKeys:SetValue(true)
		
		self.OX:SetValue(0)
		self.OY:SetValue(0)
		
		self.ScaleOffset:SetValue(300)	
		self.LTranslationX:SetValue(0)
		self.LTranslationY:SetValue(0)
		self.LTranslationZ:SetValue(2.5)
		self.SoffsetLabel:SetValue(false)
		self.LRotationX:SetValue(0)
		self.LRotationY:SetValue(0)
		self.LRotationZ:SetValue(0)
	end
	if (msg == 38) then
		self.LRotationLabel:SetValue(false)
		self.LTranslationLabel:SetValue(true)
		self.CenterOffsetLabel:SetValue(false)
		self.ScaleOffsetLabel:SetValue(true)	
		self.OpacityOffsetLabel:SetValue(true)
		self.Anim3D:SetValue(true)
		self.Anim2D:SetValue(false)
		self.AnimLength:SetValue(80)
		self.PercEnd:SetValue(0)
		self.RRan:SetValue(0)
		self.FrameOffset:SetValue(1)
		self.OpacityOffset:SetValue(0)
		self.OpValue1:SetValue(15)
		self.OpValue2:SetValue(5)
	
		self.FollPath:SetValue(false)
		self.ScaleMiddle:SetValue(false)
		self.RevKeys:SetValue(true)
		self.RanKeys:SetValue(true)
		
		self.OX:SetValue(0)
		self.OY:SetValue(0)
		
		self.ScaleOffset:SetValue(300)	
		self.LTranslationX:SetValue(0)
		self.LTranslationY:SetValue(0)
		self.LTranslationZ:SetValue(3.5)
		self.SoffsetLabel:SetValue(false)
		self.LRotationX:SetValue(0)
		self.LRotationY:SetValue(0)
		self.LRotationZ:SetValue(0)
	end
	if (msg == 39) then
		self.LRotationLabel:SetValue(false)
		self.LTranslationLabel:SetValue(true)
		self.CenterOffsetLabel:SetValue(false)
		self.ScaleOffsetLabel:SetValue(false)	
		self.OpacityOffsetLabel:SetValue(true)
		self.Anim3D:SetValue(false)
		self.Anim2D:SetValue(true)
		self.AnimLength:SetValue(10)
		self.PercEnd:SetValue(0)
		self.RRan:SetValue(0)
		self.FrameOffset:SetValue(2)
		self.OpacityOffset:SetValue(0)
		self.OpValue1:SetValue(2)
		self.OpValue2:SetValue(3)
	
		self.FollPath:SetValue(false)
		self.ScaleMiddle:SetValue(false)
		self.RevKeys:SetValue(false)
		self.RanKeys:SetValue(true)
		
		self.OX:SetValue(0)
		self.OY:SetValue(0)
		
		self.ScaleOffset:SetValue(0)	
		self.LTranslationX:SetValue(0)
		self.LTranslationY:SetValue(1)
		self.LTranslationZ:SetValue(0)
		self.SoffsetLabel:SetValue(true)
		self.LRotationX:SetValue(0)
		self.LRotationY:SetValue(0)
		self.LRotationZ:SetValue(0)
	end
-------------
--	if (msg == 50) then
	if( self.OpacityOffsetLabel:Value() == true ) then
		self.OpacityOffset:Enable(true)
		self.OpValue1:Enable(true)
		self.OpValue2:Enable(true)
	end
	
	if( self.ScaleOffsetLabel:Value() == true ) then
		self.ScaleOffset:Enable(true)
		self.ScaleMiddle:Enable(true)
	end
	
		if( self.LRotationLabel:Value() == true ) then
			if (self.Anim3D:Value() == true) then
				self.LRotationX:Enable(true)
				self.LRotationY:Enable(true)
				self.LRotationZ:Enable(true)
			elseif (self.Anim2D:Value() == true) then
				self.LRotationX:Enable(false)
				self.LRotationY:Enable(false)
				self.LRotationZ:Enable(true)
			end
			self.RRan:Enable(true)
		end
		if( self.LRotationLabel:Value() == false ) then
			self.LRotationX:Enable(false)
			self.LRotationY:Enable(false)
			self.LRotationZ:Enable(false)
			self.RRan:Enable(false)
		end
		if( self.LTranslationLabel:Value() == true ) then
			if (self.Anim3D:Value() == true) then
				self.LTranslationX:Enable(true)
				self.LTranslationY:Enable(true)
				self.LTranslationZ:Enable(true)
			elseif (self.Anim2D:Value() == true) then
				self.LTranslationX:Enable(true)
				self.LTranslationY:Enable(true)
				self.LTranslationZ:Enable(false)
			end
		end
		if( self.LTranslationLabel:Value() == false ) then
			self.LTranslationX:Enable(false)
			self.LTranslationY:Enable(false)
			self.LTranslationZ:Enable(false)
		end
	
		if( self.CenterOffsetLabel:Value() == true ) then
			self.OX:Enable(true)
			self.OY:Enable(true)
		end
		
		if( self.CenterOffsetLabel:Value() == false ) then
			self.OX:Enable(false)
			self.OY:Enable(false)
		end
	
	if( self.OpacityOffsetLabel:Value() == false ) then
		self.OpacityOffset:Enable(false)
		self.OpValue1:Enable(false)
		self.OpValue2:Enable(false)
	end
	
	if( self.ScaleOffsetLabel:Value() == false ) then
		self.ScaleOffset:Enable(false)
		self.ScaleMiddle:Enable(false)
	end
	
	if( self.LRotationLabel:Value() == false ) then
		self.LRotationX:Enable(false)
		self.LRotationY:Enable(false)
		self.LRotationZ:Enable(false)
		self.RRan:Enable(false)
	end
	
	if( self.LTranslationLabel:Value() == false ) then
		self.LTranslationX:Enable(false)
		self.LTranslationY:Enable(false)
		self.LTranslationZ:Enable(false)
	
	end
--	end	
end
--function HV_SpinningTextDialog:UpdatePreview()
--	local mesh = self.previewObj:Mesh()
--	mesh:Clear()
--
--	local numPoints = self.numPoints:IntValue()
--	numPoints = LM.Clamp(numPoints, 3, 20)
--
--	local innerRadius = self.innerRadius:FloatValue()
--	innerRadius = LM.Clamp(innerRadius, 0, 0.75)
--
--	HV_SpinningText:BuildStar(mesh, numPoints, innerRadius)
--	self.previewObj:CreateShape(true)
--	self.previewObj:Refresh()
--end
-- **************************************************
-- The guts of this script
-- **************************************************

function HV_SpinningText:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	return true
end


function HV_SpinningText:Run(moho)
	local dlog = HV_SpinningTextDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end
	
	local followLayer = moho.layer:GetFollowingLayer()
	if(HV_SpinningText.FollPath == false) then
		if(followLayer ~= null) then
			LM.GUI.Alert(1, "Oops! If you don't want to follow a path, make sure the layer is not linked to a path")
			return false
		end
	end

	if(HV_SpinningText.FollPath == true) then
		if(followLayer == null) then
			LM.GUI.Alert(1, "Oops! You must assign a path to the layer when using Follow Path")
			return false
		end
	end
	
	local fOffset = self.FrameOffset
	--print(fOffset)
	local fXtra = 0
	if (tostring(fOffset) == "1") then
	--print("one")
		fXtra = 1
	end
	local oOffset = self.OpacityOffset
	local cOffset = LM.Vector2:new_local()
	if(self.CenterOffsetLabel == true) then
		cOffset.x = self.OX
		cOffset.y = self.OY
	end
	local aLength = self.AnimLength
	
	local ang = LM.Vector3:new_local()
	local OpNd = self.OpValue1
	local OpSt = self.OpValue2
	
	ang.x = moho.layer.fRotationX:GetValue(0)
	ang.y = moho.layer.fRotationY:GetValue(0)
	ang.z = moho.layer.fRotationZ:GetValue(0)

	local trans = LM.Vector3:new_local()		
	trans = moho.layer.fTranslation:GetValue(0)
	
	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()
	local srcLayer = moho.layer
	local mesh = moho:Mesh()
	local shapeCount = mesh:CountShapes()

	moho:DuplicateLayer(srcLayer)	
	local dupLayer = moho.layer
	dupLayer:SetName(dupLayer:Name().."-Template")
	mesh = moho:Mesh()
	mesh:SelectAll()
	MOHO.DeleteSelectedPoints(mesh)

	local mCenter = LM.Vector2:new_local()
	mCenter.x = moho.layer.fTranslation:GetValue(0).x
	mCenter.y = moho.layer.fTranslation:GetValue(0).y
	local count = shapeCount

	local vRandom = 0
	local rRanMax = self.RRan * 0.01
	local rRanMin = self.RRan * -0.01
	local endCount = 0
	local theCount = shapeCount -1
	local stepCount = -1
	if (self.RevKeys == true) then
		endCount = shapeCount -1
		theCount = 0
		stepCount = 1
		if (HV_SpinningText.FollPath == true) then
			endCount = 0
			theCount = shapeCount -1
			stepCount = -1
		end
	end
	local ranTbl = {}
	for i = 1, count do
		ranTbl[i]=i
	end
	--print( ranTbl[ math.random( #ranTbl ) ] )

	for i = theCount, endCount, stepCount do
		local offsetCount = count*fOffset
		if (self.RanKeys == true) then
		    --local ndx = 1 + math.random() * (1 - #ranTbl)
			local ndx = math.random(1, #ranTbl )
			local ndx1 = tonumber(ranTbl[ndx])
			offsetCount = ndx1 * fOffset
			--print("count number: " .. ndx .. " -- Table Value: ".. ndx1)
			table.remove(ranTbl,ndx)
		end
		moho:SetSelLayer(srcLayer)
		local mesh = moho:Mesh()
		mesh:SelectNone()
		local curveID = 0
		local segID = 0
		local shape = mesh:Shape(i)
		for j = 0, shape:CountEdges() - 1 do
			curveID, segID = shape:GetEdge(j, curveID, segID)
			local curve = mesh:Curve(curveID)
			curve:Point(segID).fSelected = true
			curve:Point(segID + 1).fSelected = true
		end
		moho:Copy(mesh)
		moho:DuplicateLayer(dupLayer)
		moho.layer:SetName(moho.layer:Name().."-"..i)
		moho:Paste()

		local endRotationZ = moho.layer.fRotationZ:GetValue(0)
		local endRotationY = moho.layer.fRotationY:GetValue(0)
		local endRotationX = moho.layer.fRotationX:GetValue(0)
		local endScale = moho.layer.fScale:GetValue(0)
		local endTranslation = moho.layer.fTranslation:GetValue(0)
		
		local tmpScale = LM.Vector3:new_local()
		local tmpPerc =  self.ScaleOffset * 0.01
		tmpScale:Set(tmpPerc, tmpPerc, tmpPerc)		
		
--------------- Opacity Keys ------------

		if( self.OpacityOffsetLabel == true ) then
			if(self.RevKeys == false) then
				moho.layer.fAlpha:SetValue(1, (oOffset*0.1))
				moho.layer.fAlpha:SetValue(offsetCount+fXtra+OpSt, oOffset*0.1)
				moho.layer.fAlpha:SetValue(offsetCount+fXtra+OpSt+OpNd,1)
			end		
			if(self.RevKeys == true) then
				moho.layer.fAlpha:SetValue(1, 1)
				moho.layer.fAlpha:SetValue(offsetCount+fXtra+OpSt, 1)
				moho.layer.fAlpha:SetValue(offsetCount+fXtra+OpSt+OpNd, oOffset*0.1)
			end		
		end		
		
--------------- Set new layer origin ------------
		moho.layer:SetOrigin(mesh:SelectedCenter()+cOffset)
		local tmpMesh = LM.Vector2:new_local()
		local noOffset = LM.Vector3:new_local()
		tmpMesh.x = mCenter.x - mesh:SelectedCenter().x
		tmpMesh.y = mCenter.y - mesh:SelectedCenter().y
		trans.x = (tmpMesh.x *-1)
		trans.y = (tmpMesh.y *-1)
--		noOffset.x = tmpMesh.x + self.LTranslationX
--		noOffset.y = tmpMesh.y + self.LTranslationY
		
--------------- Follow Path Keys ------------

		if(HV_SpinningText.FollPath == true) then
			moho.layer:SetOrigin(mesh:SelectedCenter())
			if(self.RevKeys == false) then
				moho.layer.fFollowing:SetValue(aLength+((offsetCount)+fXtra), 1.0)
				moho.layer.fFollowing:SetValue((offsetCount)+fXtra, 0)
				moho.layer.fFollowing:SetValue(1, 0)
			end
			if(self.RevKeys == true) then
				moho.layer.fFollowing:SetValue(aLength+((offsetCount)+fXtra), 0)
				moho.layer.fFollowing:SetValue((offsetCount)+fXtra, 1.0)
				moho.layer.fFollowing:SetValue(1, 1.0)
			end

		end
		
---------------- Rotation Keys -----------

		if( self.LRotationLabel == true ) then
			--vRandom = math.random(math.tointeger(rRanMin), math.tointeger(rRanMax))-- * .01
			vRandom = rRanMin + math.random() * (rRanMax-rRanMin)
			if (self.Anim2D == true) then
				ang.z = math.rad(self.LRotationZ) + (vRandom * math.rad(self.LRotationZ))
			end
			if (self.Anim3D == true) then
				ang.x = math.rad(self.LRotationX) + (vRandom * math.rad(self.LRotationX))
				ang.y = math.rad(self.LRotationY) + (vRandom * math.rad(self.LRotationY))	
				ang.z = math.rad(self.LRotationZ) + (vRandom * math.rad(self.LRotationZ))
			end
			if(self.RevKeys == false) then
				moho.layer.fRotationX:SetValue(aLength+((offsetCount)+fXtra), endRotationX)
				moho.layer.fRotationY:SetValue(aLength+((offsetCount)+fXtra), endRotationY)
				moho.layer.fRotationZ:SetValue(aLength+((offsetCount)+fXtra), endRotationZ)
				
				moho.layer.fRotationX:SetValue(1, endRotationX)
				moho.layer.fRotationY:SetValue(1, endRotationY)
				moho.layer.fRotationZ:SetValue(1, endRotationZ)
				
				moho.layer.fRotationX:SetValue((offsetCount)+fXtra, ang.x)
				moho.layer.fRotationY:SetValue((offsetCount)+fXtra, ang.y)
				moho.layer.fRotationZ:SetValue((offsetCount)+fXtra, ang.z)
				moho.layer.fRotationX:SetValue(1, ang.x)
				moho.layer.fRotationY:SetValue(1, ang.y)
				moho.layer.fRotationZ:SetValue(1, ang.z)
			end
			if(self.RevKeys == true) then
				moho.layer.fRotationX:SetValue(aLength+((offsetCount)+fXtra), ang.x)
				moho.layer.fRotationY:SetValue(aLength+((offsetCount)+fXtra), ang.y)
				moho.layer.fRotationZ:SetValue(aLength+((offsetCount)+fXtra), ang.z)
				
				moho.layer.fRotationX:SetValue(1, ang.x)
				moho.layer.fRotationY:SetValue(1, ang.y)
				moho.layer.fRotationZ:SetValue(1, ang.z)
				
				moho.layer.fRotationX:SetValue((offsetCount)+fXtra, endRotationX)
				moho.layer.fRotationY:SetValue((offsetCount)+fXtra, endRotationY)
				moho.layer.fRotationZ:SetValue((offsetCount)+fXtra, endRotationZ)
				moho.layer.fRotationX:SetValue(1, endRotationX)
				moho.layer.fRotationY:SetValue(1, endRotationY)
				moho.layer.fRotationZ:SetValue(1, endRotationZ)
			end
		end
			--print(ang.z)		
------------ Translation Keys -----------------
		
		if (self.LTranslationLabel == true) then
			trans.x = (tmpMesh.x *-1) - HV_SpinningText.LTranslationX
			trans.y = (tmpMesh.y *-1) - HV_SpinningText.LTranslationY
			if (self.Anim3D == true) then
				trans.z = self.LTranslationZ
				noOffset.z = self.LTranslationZ
			end
		end	
		if(HV_SpinningText.FollPath == false) then
			trans.x = trans.x*-1
			trans.y = trans.y*-1
			if (self.SoffsetLabel == true) then
				local zedPos = moho.layer.fTranslation:GetValue(0)
				--trans = zedPos + trans
				trans.z = self.LTranslationZ
				trans.x = self.LTranslationX
				trans.y = self.LTranslationY
			end
			if(self.RevKeys == false) then
				moho.layer.fTranslation:SetValue(1, trans)
				moho.layer.fTranslation:SetValue((offsetCount)+fXtra, trans)
				moho.layer.fTranslation:SetValue(aLength+((offsetCount)+fXtra), endTranslation)
			end
			if(self.RevKeys == true) then
				moho.layer.fTranslation:SetValue(1, endTranslation)
				moho.layer.fTranslation:SetValue((offsetCount)+fXtra, endTranslation)
				moho.layer.fTranslation:SetValue(aLength+((offsetCount)+fXtra), trans)
			end
		end
		if(HV_SpinningText.FollPath == true) then
			local tmpZ = trans.z
			trans.z = endTranslation.z
			endTranslation.z = tmpZ
			
			if(self.RevKeys == false) then
				moho.layer.fTranslation:SetValue(1, endTranslation)
				moho.layer.fTranslation:SetValue(offsetCount+fXtra, endTranslation)
				moho.layer.fTranslation:SetValue((aLength+offsetCount+fXtra)-HV_SpinningText.PercEnd, endTranslation)
				moho.layer.fTranslation:SetValue(aLength+((offsetCount)+fXtra), trans)
			end
			if(self.RevKeys == true) then
				moho.layer.fTranslation:SetValue(1, trans)
				moho.layer.fTranslation:SetValue((offsetCount)+fXtra, trans)
				moho.layer.fTranslation:SetValue((offsetCount+fXtra)+(HV_SpinningText.PercEnd), endTranslation)
			end
		end
		
------------- Scale Keys --------------

		if(HV_SpinningText.ScaleOffsetLabel == true) then
			if(HV_SpinningText.ScaleMiddle == true) then
				local tmpFrame = math.ceil((aLength/2)+((offsetCount)+fXtra))
				
				moho.layer.fScale:SetValue(aLength+((offsetCount)+fXtra), endScale)
				moho.layer.fScale:SetValue(tmpFrame, tmpScale)
				moho.layer.fScale:SetValue(1, endScale)
				moho.layer.fScale:SetValue((offsetCount)+fXtra, endScale)
			end
			
			if(HV_SpinningText.ScaleMiddle == false) then
				if(self.RevKeys == false) then
					moho.layer.fScale:SetValue(aLength+((offsetCount)+fXtra), endScale)
					moho.layer.fScale:SetValue((offsetCount)+fXtra, tmpScale)
					moho.layer.fScale:SetValue(1, tmpScale)
				end
				if(self.RevKeys == true) then
					moho.layer.fScale:SetValue(aLength+((offsetCount)+fXtra), tmpScale)
					moho.layer.fScale:SetValue((offsetCount)+fXtra, endScale)
					moho.layer.fScale:SetValue(1, endScale)
				end
			end
		end
		
		
		moho:SetSelLayer(srcLayer)
		if i == (shapeCount -1) then
			mesh:SelectNone()
		end
		count = count-1
	end
	moho:DeleteLayer(dupLayer)
	moho.layer:SetVisible(false)
end