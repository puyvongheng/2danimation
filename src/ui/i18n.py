"""Application internationalization (i18n) — English, ខ្មែរ (Khmer), and English + ខ្មែរ."""
from __future__ import annotations

import re

from PySide6.QtCore import QSettings

LANG_EN = "en"
LANG_KM = "km"
LANG_EN_KM = "en_km"

_KHMER_RE = re.compile(r"[\u1780-\u17FF]")
_BILINGUAL_PAREN_RE = re.compile(r"^(.*?)\s*\(([^()]*[\u1780-\u17FF][^()]*)\)\s*$")

_TRANSLATIONS: dict[str, tuple[str, str]] = {
    # key: (English, Khmer)
    "app_title": ("2D Cartoon Animation Studio", "កម្មវិធីគំនូរជីវចល ២D"),
    # Menus
    "menu_file": ("&File", "ឯកសារ"),
    "menu_edit": ("&Edit", "កែសម្រួល"),
    "menu_draw": ("&Draw", "គូរ"),
    "menu_view": ("&View", "ទិដ្ឋភាព"),
    "menu_anim": ("&Animation", "ចលនា"),
    "menu_bone": ("&Bone", "ឆ្អឹង"),
    "menu_scripts": ("&Scripts", "ស្គ្រីប"),
    "menu_window": ("&Window", "បង្អួច"),
    "menu_help": ("&Help", "ជំនួយ"),
    # Docks
    "dock_tools": ("Tools", "ឧបករណ៍"),
    "dock_layers": ("Layers", "ស្រទាប់"),
    "dock_props": ("Properties", "លក្ខណៈសម្បត្តិ"),
    "dock_library": ("Library", "បណ្ណាល័យ"),
    "dock_actions": ("Actions", "កាយវិការ"),
    "dock_srt": ("SRT / CC & Voice", "អក្សររត់ និងសំឡេង"),
    "dock_brushes": ("Brushes", "ជក់គូរ"),
    "dock_swatches": ("Swatches", "ពណ៌គំរូ"),
    "dock_pathfinder": ("Pathfinder", "បំបែក និងផ្គុំរាង"),
    "dock_gradient": ("Gradient", "ពណ៌ជម្រាល"),
    "dock_style": ("Style", "រចនាប័ទ្ម"),
    "dock_bone_bind": ("Bone Bind", "ភ្ជាប់ឆ្អឹង"),
    "dock_timeline": ("Timeline", "ខ្សែពេលវេលា"),
    "dock_console": ("Console & Process", "កុងសូល"),
    "dock_video": ("Video Editor", "កាត់តវីដេអូ"),
    # Common UI / Settings
    "home": ("Home", "ទំព័រដើម"),
    "settings_title": ("App Settings & Preferences", "ការកំណត់កម្មវិធី"),
    "language_lbl": ("Language:", "ភាសា:"),
    "theme_lbl": ("UI Theme:", "ផ្ទាំងពណ៌:"),
    "rulers_chk": ("Show Stage Rulers", "បង្ហាញបន្ទាត់ខ្នាត"),
    "guides_chk": ("Show Guidelines", "បង្ហាញខ្សែបន្ទាត់ជំនួយ"),
    "gpu_chk": ("GPU Hardware Acceleration", "បង្កើនល្បឿន GPU"),
    "autosave_lbl": ("Auto-Save Interval:", "រក្សាទុកស្វ័យប្រវត្តិ:"),
    "clear_guides": ("Clear Guidelines", "លុបខ្សែជំនួយ"),
    "save_apply": ("Save & Apply", "រក្សាទុក និងអនុវត្ត"),
    "cancel": ("Cancel", "បោះបង់"),
}

# Phrase table for auto-translating existing UI widgets, menus, labels & buttons
_PHRASES: dict[str, tuple[str, str]] = {
    # Properties Panel
    "No Layer Selected": ("No Layer Selected", "មិនទាន់រើសស្រទាប់"),
    "Vector Shape Style": ("Vector Shape Style", "រចនាប័ទ្មរាងវ៉ិចទ័រ"),
    "Enable Fill": ("Enable Fill", "បើកពណ៌ផ្ទៃ"),
    "Fill Color": ("Fill Color", "ពណ៌ផ្ទៃ"),
    "Enable Stroke": ("Enable Stroke", "បើកស៊ុម"),
    "Stroke Color": ("Stroke Color", "ពណ៌ស៊ុម"),
    "Gradient Fill": ("Gradient Fill", "ពណ៌ជម្រាល"),
    "Gradient End": ("Gradient End", "ពណ៌ចុងជម្រាល"),
    "Glow": ("Glow", "ពន្លឺជុំវិញ"),
    "Glow Color": ("Glow Color", "ពណ៌ពន្លឺ"),
    "Glow Size": ("Glow Size", "ទំហំពន្លឺ"),
    "Glow Blur": ("Glow Blur", "ភាពព្រិលពន្លឺ"),
    "Glow Intensity": ("Glow Intensity", "កម្រិតភ្លឺ"),
    "Glow Spread": ("Glow Spread", "ការរីកពន្លឺ"),
    "Shadow": ("Shadow", "ស្រមោល"),
    "Shadow Color": ("Shadow Color", "ពណ៌ស្រមោល"),
    "Drop Shadow": ("Drop Shadow", "ស្រមោលធ្លាក់"),
    "Perspective Shadow": ("Perspective Shadow", "ស្រមោលប្លង់"),
    "Motion Blur": ("Motion Blur", "ព្រិលចលនា"),
    "Wavy / Noise": ("Wavy / Noise", "រលក / រំញ័រ"),
    "Rotate to Path": ("Rotate to Path", "បង្វិលតាមខ្សែ"),
    "Image Texture...": ("Image Texture...", "រូបភាពផ្ទៃ..."),
    "Clear Texture": ("Clear Texture", "លុបរូបភាពផ្ទៃ"),
    "Reset Shape Points to Default": ("Reset Shape Points to Default", "កំណត់ចំណុចរាងឡើងវិញ"),
    "Selected Bone": ("Selected Bone", "ឆ្អឹងដែលបានរើស"),
    "Angle Limits": ("Angle Limits", "កំណត់មុំបង្វិល"),
    "Independent Angle": ("Independent Angle", "មុំឯករាជ្យ"),
    "Bone Color...": ("Bone Color...", "ពណ៌ឆ្អឹង..."),
    "Squash & Stretch Scaling": ("Squash & Stretch Scaling", "ពង្រីកបង្រួមយឺត"),
    "Bold": ("Bold", "ដិត"),
    "Italic": ("Italic", "ទ្រេត"),
    "Text Color": ("Text Color", "ពណ៌អក្សរ"),
    "Outline Color": ("Outline Color", "ពណ៌ស៊ុមអក្សរ"),
    "Drift Color": ("Drift Color", "ពណ៌បន្ទាត់"),
    "Align & Quick Actions": ("Align & Quick Actions", "តម្រឹម និងសកម្មភាពរហ័ស"),
    "Align to Stage": ("Align to Stage", "តម្រឹមតាមឆាក"),
    "Quick Actions": ("Quick Actions", "សកម្មភាពរហ័ស"),
    "Flip H": ("Flip H", "ត្រឡប់ឆ្វេង-ស្តាំ"),
    "Flip V": ("Flip V", "ត្រឡប់លើ-ក្រោម"),
    "Peak": ("Peak", "ជ្រុងស្រួច"),
    "Smooth": ("Smooth", "កោងរលូន"),
    "Split Curve": ("Split Curve", "បំបែកខ្សែកោង"),
    "Search All": ("Search All", "ស្វែងរកទាំងអស់"),
    "Stage": ("Stage", "ឆាក"),
    "Render Preview": ("Render Preview", "មើលលទ្ធផល"),
    "Fit": ("Fit", "សមល្មម"),
    "Theme": ("Theme", "ពណ៌ផ្ទាំង"),
    "Full": ("Full", "ពេញអេក្រង់"),
    # Timeline & Controls
    "Play": ("Play", "ចាក់"),
    "Pause": ("Pause", "ផ្អាក"),
    "Stop": ("Stop", "ឈប់"),
    "Loop": ("Loop", "ចាក់សារឡើងវិញ"),
    "Frame:": ("Frame:", "ហ្វ្រេម:"),
    "FPS:": ("FPS:", "FPS:"),
    "Total:": ("Total:", "សរុប:"),
    # Actions & Khmer-only labels
    "ត្រឹម Frame:": ("Until Frame:", "ត្រឹម Frame:"),
    "ពី:": ("From:", "ពី:"),
    "ដល់:": ("To:", "ដល់:"),
    # Home Dashboard
    "HOME DASHBOARD": ("HOME DASHBOARD", "ផ្ទាំងដើម"),
    "Recent & Saved Projects": ("Recent & Saved Projects", "គម្រោងថ្មីៗ និងបានរក្សាទុក"),
    "Refresh": ("Refresh", "ផ្ទុកឡើងវិញ"),
    "Browse files...": ("Browse files...", "រកមើលឯកសារ..."),
    "Demo project": ("Demo project", "គម្រោងគំរូ"),
    "New Project": ("New Project", "គម្រោងថ្មី"),
    "Open Stage": ("Open Stage", "បើកឆាក"),
    # Toolbar section headers
    "Draw": ("Draw", "គូរ"),
    "Fill": ("Fill", "ចាក់ពណ៌"),
    "Bone": ("Bone", "ឆ្អឹង"),
    "Special": ("Special", "ពិសេស"),
    "Layer": ("Layer", "ស្រទាប់"),
    "Camera": ("Camera", "កាមេរ៉ា"),
    "3D": ("3D", "៣D"),
    "Workspace": ("Workspace", "ផ្ទៃការងារ"),
    # Bone Constraints Dialog & Bone Options
    "Bone Constraints": ("Bone Constraints", "ដែនកំណត់ឆ្អឹង"),
    "Constraints": ("Constraints", "ដែនកំណត់"),
    "Angle constraints": ("Angle constraints", "កំណត់មុំបង្វិល"),
    "Independent angle": ("Independent angle", "មុំឯករាជ្យ"),
    "Squash and stretch scaling": ("Squash and stretch scaling", "ពង្រីកបង្រួមយឺត"),
    "Inverse Kinematics": ("Inverse Kinematics", "ចលនាឆ្អឹង IK"),
    "Target": ("Target", "គោលដៅ"),
    "<None>": ("<None>", "<គ្មាន>"),
    "None": ("None", "គ្មាន"),
    "Ignored by IK": ("Ignored by IK", "មិនរាប់បញ្ចូល IK"),
    "Arc IK solver": ("Arc IK solver", "ដោះស្រាយ Arc IK"),
    "Maximum IK stretching": ("Maximum IK stretching", "ពន្លាត IK អតិបរមា"),
    "Control Bones": ("Control Bones", "ឆ្អឹងគ្រប់គ្រង"),
    "Angle": ("Angle", "មុំ"),
    "Position": ("Position", "ទីតាំង"),
    "Position X": ("Position X", "ទីតាំង X"),
    "Scale": ("Scale", "ទំហំ"),
    "Length": ("Length", "ប្រវែង"),
    "Delay": ("Delay", "ពន្យារពេល"),
    "Bone dynamics": ("Bone dynamics", "ថាមវន្តឆ្អឹង"),
    "Torque": ("Torque", "កម្លាំងបង្វិល"),
    "Spring": ("Spring", "រ៉ឺស័រ"),
    "Damping": ("Damping", "បន្ថយរំញ័រ"),
    "Weight": ("Weight", "ទម្ងន់"),
    "Wind": ("Wind", "ខ្យល់"),
    "Bone strength": ("Bone strength", "កម្លាំងឆ្អឹង"),
    "Fit Bone": ("Fit Bone", "សមឆ្អឹង"),
    "Fit All": ("Fit All", "សមទាំងអស់"),
    "Bone Bind": ("Bone Bind", "ភ្ជាប់ឆ្អឹង"),
    "Bind Points": ("Bind Points", "ភ្ជាប់ចំណុច"),
    "Show path": ("Show path", "បង្ហាញគន្លង"),
    "Show label": ("Show label", "បង្ហាញឈ្មោះ"),
    "Reset": ("Reset", "កំណត់ឡើងវិញ"),
    "Close": ("Close", "បិទ"),
    # Options Bar, Layer Settings, Actions & Video Editor
    "Layer Settings": ("Layer Settings", "ការកំណត់ស្រទាប់"),
    "Onion Skins": ("Onion Skins", "ស្រទាប់ខ្ទឹម"),
    "+ Key": ("+ Key", "+ គន្លឹះ"),
    "Graphs": ("Graphs", "ក្រាហ្វ"),
    "Auto-fill": ("Auto-fill", "ផ្ទៃស្វ័យប្រវត្តិ"),
    "Auto-stroke": ("Auto-stroke", "ស៊ុមស្វ័យប្រវត្តិ"),
    "Stroke": ("Stroke", "ស៊ុម"),
    "Size": ("Size", "ទំហំ"),
    "Opacity": ("Opacity", "ភាពថ្លា"),
    "Blend": ("Blend", "របៀបលាយ"),
    "Name": ("Name", "ឈ្មោះ"),
    "Visible": ("Visible", "បង្ហាញ"),
    "General": ("General", "ទូទៅ"),
    "Shadows": ("Shadows", "ស្រមោល"),
    "Vectors": ("Vectors", "វ៉ិចទ័រ"),
    "3D Options": ("3D Options", "ជម្រើស ៣D"),
    "Masking": ("Masking", "ម៉ាស"),
    "Depth Sort": ("Depth Sort", "តម្រៀបជម្រៅ"),
    "Image": ("Image", "រូបភាព"),
    "Video": ("Video", "វីដេអូ"),
    "Switch": ("Switch", "ប្តូរស្រទាប់"),
    "Particles": ("Particles", "ភាគល្អិត"),
    "Effects  Style": ("Effects / Style", "បែបផែន / រចនាប័ទ្ម"),
    "Effects / Style": ("Effects / Style", "បែបផែន / រចនាប័ទ្ម"),
    "Noise Settings": ("Noise Settings", "ការកំណត់រំញ័រ"),
    "Noisy outlines": ("Noisy outlines", "ស៊ុមរំញ័រ"),
    "Noisy fills": ("Noisy fills", "ផ្ទៃរំញ័រ"),
    "Animated noise": ("Animated noise", "រំញ័រមានចលនា"),
    "Extra sketchy": ("Extra sketchy", "គំនូសព្រាងបន្ថែម"),
    "Offset": ("Offset", "គម្លាត"),
    "Interval (frames)": ("Interval (frames)", "ចន្លោះហ្វ្រេម"),
    "Line count": ("Line count", "ចំនួនបន្ទាត់"),
    "Select warp layer": ("Select warp layer", "ជ្រើសស្រទាប់ពត់"),
    "All": ("All", "ទាំងអស់"),
    "Regular": ("Regular", "ធម្មតា"),
    "Morphs": ("Morphs", "ទឹកមុខ"),
    "Smart Bones": ("Smart Bones", "ឆ្អឹងឆ្លាត"),
    "Sort": ("Sort", "តម្រៀប"),
    "Filter": ("Filter", "ច្រោះ"),
    "Filter actions...": ("Filter actions...", "ស្វែងរកកាយវិការ..."),
    "Name contains...": ("Name contains...", "ឈ្មោះមាន..."),
    "Linear": ("Linear", "ត្រង់"),
    "Ease In": ("Ease In", "យឺតដើម"),
    "Ease Out": ("Ease Out", "យឺតចុង"),
    "Ease In/Out": ("Ease In/Out", "យឺតដើម-ចុង"),
    "Ease In-Out": ("Ease In-Out", "យឺតដើម-ចុង"),
    "Bezier": ("Bezier", "បេហ្ស៊ីយ៉េ"),
    "Step": ("Step", "ជំហាន"),
    "Noisy": ("Noisy", "រំញ័រ"),
    "Cycle": ("Cycle", "វិលជុំ"),
    "Bounce": ("Bounce", "លោតខ្ទាត"),
    "Elastic": ("Elastic", "យឺតដូចកៅស៊ូ"),
    "Stagger": ("Stagger", "ឆ្លាស់"),
    "Split": ("Split", "កាត់"),
    "Import": ("Import", "នាំចូល"),
    "Export": ("Export", "នាំចេញ"),
    "Blur": ("Blur", "ព្រិល"),
    "Trim": ("Trim", "កាត់តម្រឹម"),
    "Merge": ("Merge", "រួមបញ្ចូល"),
    "Ripple Cut": ("Ripple Cut", "កាត់ទាញជាប់"),
    "Delete": ("Delete", "លុប"),
    "Duplicate": ("Duplicate", "ចម្លងបន្ថែម"),
    "Copy": ("Copy", "ចម្លង"),
    "Paste": ("Paste", "បិទភ្ជាប់"),
    "Cut": ("Cut", "កាត់ចេញ"),
    "Undo": ("Undo", "ត្រឡប់ក្រោយ"),
    "Redo": ("Redo", "ធ្វើឡើងវិញ"),
    "Select All": ("Select All", "ជ្រើសទាំងអស់"),
    "Invert": ("Invert", "ជ្រើសបញ្ច្រាស"),
    "Clear": ("Clear", "សម្អាត"),
    "OK": ("OK", "យល់ព្រម"),
    "Apply": ("Apply", "អនុវត្ត"),
    "Cancel": ("Cancel", "បោះបង់"),
    "Save": ("Save", "រក្សាទុក"),
    "Open": ("Open", "បើក"),
    "New": ("New", "ថ្មី"),
    "Settings": ("Settings", "ការកំណត់"),
    "Preferences": ("Preferences", "ចំណូលចិត្ត"),
    "Color / FX": ("Color / FX", "ពណ៌ / បែបផែន"),
    "Lasso mode": ("Lasso mode", "របៀបគូសវង់"),
    "Auto-weld": ("Auto-weld", "ផ្សារស្វ័យប្រវត្តិ"),
    "Sharp corners": ("Sharp corners", "ជ្រុងស្រួច"),
    "Ctrl to curve": ("Ctrl to curve", "ចុច Ctrl ដើម្បីកោង"),
    "Sides": ("Sides", "ជ្រុង"),
    "Points": ("Points", "ចំណុច"),
    "Inner %": ("Inner %", "ខាងក្នុង %"),
    "Enter text": ("Enter text", "បញ្ចូលអក្សរ"),
    "Justification": ("Justification", "ការតម្រឹម"),
    "Left": ("Left", "ឆ្វេង"),
    "Center": ("Center", "កណ្តាល"),
    "Right": ("Right", "ស្តាំ"),
    "Normal": ("Normal", "ធម្មតា"),
    "Multiply": ("Multiply", "គុណពណ៌"),
    "Screen": ("Screen", "បំភ្លឺ"),
    "Add": ("Add", "បូកពន្លឺ"),
    "Overlay": ("Overlay", "ត្រួតលើ"),
    "Insert Text": ("Insert Text", "បញ្ចូលអក្សរ"),
    "Motion Graphs": ("Motion Graphs", "ក្រាហ្វចលនា"),
    "Make Active": ("Make Active", "បើកកែ"),
    "Insert Reference": ("Insert Reference", "បញ្ចូលយោង"),
    "Insert Copy": ("Insert Copy", "បញ្ចូលចម្លង"),
    "Add Keyframe": ("Add Keyframe", "បន្ថែម Keyframe"),
    "Select Keys To Right": ("Select Keys To Right", "ជ្រើស Key ខាងស្តាំ"),
    # Top Navigation Menus & Docks
    "Home": ("Home", "ទំព័រដើម"),
    "File": ("File", "ឯកសារ"),
    "Edit": ("Edit", "កែសម្រួល"),
    "View": ("View", "ទិដ្ឋភាព"),
    "Animation": ("Animation", "ចលនា"),
    "Scripts": ("Scripts", "ស្គ្រីប"),
    "Window": ("Window", "បង្អួច"),
    "Help": ("Help", "ជំនួយ"),
    "Style": ("Style", "រចនាប័ទ្ម"),
    # Menu Actions
    "New Blank Project (New Tab)": ("New Blank Project (New Tab)", "គម្រោងទទេថ្មី (ផ្ទាំងថ្មី)"),
    "Load Demo Cartoon Rig": ("Load Demo Cartoon Rig", "ផ្ទុកតួអង្គគំនូរជីវចលគំរូ"),
    "Open Project (.anim)...": ("Open Project (.anim)...", "បើកគម្រោង (.anim)..."),
    "Save Project (.anim)": ("Save Project (.anim)", "រក្សាទុកគម្រោង (.anim)"),
    "Save Project As (.anim)...": ("Save Project As (.anim)...", "រក្សាទុកគម្រោងជា (.anim)..."),
    "Save Incremental (+1 Version)": ("Save Incremental (+1 Version)", "រក្សាទុកកំណែថ្មី (+1)"),
    "Import PNG/Image Layer...": ("Import PNG/Image Layer...", "នាំចូលស្រទាប់រូបភាព PNG..."),
    "Import 3D Object (.obj)...": ("Import 3D Object (.obj)...", "នាំចូលវត្ថុ 3D (.obj)..."),
    "Import Vector (SVG / EPS / AI)...": ("Import Vector (SVG / EPS / AI)...", "នាំចូលវ៉ិចទ័រ (SVG / EPS / AI)..."),
    "Import WAV / MP3 Audio...": ("Import WAV / MP3 Audio...", "នាំចូលសំឡេង WAV / MP3..."),
    "Import Media / Video (MP4 / PNG / MP3 / SVG)...": ("Import Media / Video (MP4 / PNG / MP3 / SVG)...", "នាំចូលមេឌៀ / វីដេអូ..."),
    "Import Subtitles (.srt)...": ("Import Subtitles (.srt)...", "នាំចូលអក្សររត់ (.srt)..."),
    "Add TTS Voice (Khmer / English)...": ("Add TTS Voice (Khmer / English)...", "បន្ថែមសំឡេង TTS (ខ្មែរ / អង់គ្លេស)..."),
    "Record Voice (Microphone)...": ("Record Voice (Microphone)...", "ថតសំឡេង (មីក្រូហ្វូន)..."),
    "Export Video / PNG...": ("Export Video / PNG...", "នាំចេញវីដេអូ / PNG..."),
    "Project Settings (Resolution / FPS)...": ("Project Settings (Resolution / FPS)...", "ការកំណត់គម្រោង (ទំហំ / FPS)..."),
    "Flip Layer Horizontally": ("Flip Layer Horizontally", "ត្រឡប់ស្រទាប់ឆ្វេង-ស្តាំ"),
    "Flip Layer Vertically": ("Flip Layer Vertically", "ត្រឡប់ស្រទាប់លើ-ក្រោម"),
    "Copy Keyframe(s)": ("Copy Keyframe(s)", "ចម្លង Keyframe"),
    "Paste Keyframe(s)": ("Paste Keyframe(s)", "បិទភ្ជាប់ Keyframe"),
    "Delete Keyframe(s) at Frame": ("Delete Keyframe(s) at Frame", "លុប Keyframe នៅហ្វ្រេមនេះ"),
    "Raise Shape Order": ("Raise Shape Order", "លើករាងឡើងលើ"),
    "Lower Shape Order": ("Lower Shape Order", "ទម្លាក់រាងចុះក្រោម"),
    "Copy Style": ("Copy Style", "ចម្លងរចនាប័ទ្ម"),
    "Paste Style": ("Paste Style", "បិទភ្ជាប់រចនាប័ទ្ម"),
    "Copy Layer (Duplicate)": ("Copy Layer (Duplicate)", "ចម្លងស្រទាប់"),
    "Select None": ("Select None", "ដកការជ្រើសទាំងអស់"),
    "Edit Keyboard Shortcuts...": ("Edit Keyboard Shortcuts...", "កែផ្លូវកាត់ក្ដារចុច..."),
    "Preferences...": ("Preferences...", "ការកំណត់កម្មវិធី..."),
    "Clear / Delete Selected": ("Clear / Delete Selected", "លុបរបស់ដែលបានជ្រើស"),
    "Snap To Grid": ("Snap To Grid", "ភ្ជាប់តាមក្រឡា"),
    "Raise Shape": ("Raise Shape", "លើករាងឡើងលើ"),
    "Lower Shape": ("Lower Shape", "ទម្លាក់រាងចុះក្រោម"),
    "Create Mesh Layer": ("Create Mesh Layer", "បង្កើតស្រទាប់សំណាញ់"),
    "Triangulate 2D Mesh": ("Triangulate 2D Mesh", "បំបែកសំណាញ់ត្រីកោណ 2D"),
    "Create Curver Layer": ("Create Curver Layer", "បង្កើតស្រទាប់ Curver"),
    "Weld Crossings": ("Weld Crossings", "ផ្សារចំណុចប្រសព្វ"),
    "Unite Shapes": ("Unite Shapes", "ផ្សារភ្ជាប់រូបរាង"),
    "Subtract Front Shape": ("Subtract Front Shape", "កាត់រូបរាង"),
    "Intersect Shapes": ("Intersect Shapes", "យកចំណុចប្រសព្វ"),
    "Zoom In": ("Zoom In", "ពង្រីក"),
    "Zoom Out": ("Zoom Out", "បង្រួម"),
    "Reset Camera View": ("Reset Camera View", "កំណត់ទិដ្ឋភាពកាមេរ៉ាឡើងវិញ"),
    "Show Bones": ("Show Bones", "បង្ហាញឆ្អឹង"),
    "Onion Skinning": ("Onion Skinning", "ស្រទាប់ខ្ទឹម"),
    "Safe Margins & 3×3 Grid": ("Safe Margins & 3×3 Grid", "គែមសុវត្ថិភាព និងក្រឡា 3×3"),
    "Clear Guidelines": ("Clear Guidelines", "លុបខ្សែជំនួយ"),
    "Clear Tracing Image": ("Clear Tracing Image", "លុបរូបគំរូគូរតាម"),
    "Preview Frame (Full Effects)": ("Preview Frame (Full Effects)", "មើលហ្វ្រេមជាមុន (បែបផែនពេញ)"),
    "Play / Pause": ("Play / Pause", "ចាក់ / ផ្អាក"),
    "Insert Keyframe": ("Insert Keyframe", "បន្ថែម Keyframe"),
    "Delete Keyframe": ("Delete Keyframe", "លុប Keyframe"),
    "Clear Animation from Layer": ("Clear Animation from Layer", "លុបចលនាចេញពីស្រទាប់"),
    "Clear Animation from Document": ("Clear Animation from Document", "លុបចលនាចេញពីគម្រោង"),
    "Auto-Bind Points to Bones": ("Auto-Bind Points to Bones", "ភ្ជាប់ចំណុចទៅឆ្អឹងស្វ័យប្រវត្តិ"),
    "Add TTS Voice...": ("Add TTS Voice...", "បន្ថែមសំឡេង TTS..."),
    "Auto Lip-Sync": ("Auto Lip-Sync", "ធ្វើចលនាមាត់ស្វ័យប្រវត្តិ"),
    "Release Layer": ("Release Layer", "ដោះស្រទាប់ចេញពីឆ្អឹង"),
    "Flexi-Bind (All Bones)": ("Flexi-Bind (All Bones)", "ភ្ជាប់បត់បែន (ឆ្អឹងទាំងអស់)"),
    "Reset All Bone Rigging": ("Reset All Bone Rigging", "កំណត់ការភ្ជាប់ឆ្អឹងឡើងវិញទាំងអស់"),
    "Show All Bones": ("Show All Bones", "បង្ហាញឆ្អឹងទាំងអស់"),
    "Make Smart Bone Dial...": ("Make Smart Bone Dial...", "បង្កើត Smart Bone Dial..."),
    "Freeze Pose": ("Freeze Pose", "ចាក់សោឥរិយាបថ"),
    "Reset Bone": ("Reset Bone", "កំណត់ឆ្អឹងឡើងវិញ"),
    "Release Layer & Points": ("Release Layer & Points", "ដោះស្រទាប់ និងចំណុចចេញ"),
    "Save Workspace Layout": ("Save Workspace Layout", "រក្សាទុកប្លង់ផ្ទៃការងារ"),
    "Load Workspace Layout": ("Load Workspace Layout", "ផ្ទុកប្លង់ផ្ទៃការងារ"),
    "Fullscreen Stage (F11)": ("Fullscreen Stage (F11)", "ឆាកពេញអេក្រង់ (F11)"),
    "Reset Workspace Layout": ("Reset Workspace Layout", "កំណត់ប្លង់ផ្ទៃការងារឡើងវិញ"),
    "Character Wizard...": ("Character Wizard...", "អ្នកជំនួយបង្កើតតួអង្គ..."),
    "Audio Recording...": ("Audio Recording...", "ថតសំឡេង..."),
    "Blend Morphs...": ("Blend Morphs...", "លាយទឹកមុខ Morphs..."),
    "Layer Settings...": ("Layer Settings...", "ការកំណត់ស្រទាប់..."),
    "Shortcuts & Quick Guide": ("Shortcuts & Quick Guide", "ផ្លូវកាត់ និងមគ្គុទ្ទេសក៍រហ័ស"),
    "About": ("About", "អំពីកម្មវិធី"),
    # Bone Options Bar
    "Select Bone": ("Select Bone", "ជ្រើសឆ្អឹង"),
    "Bone Constraints ▼": ("Bone Constraints ▼", "ដែនកំណត់ឆ្អឹង ▼"),
    "🦴 Bone Bind ▾": ("🦴 Bone Bind ▾", "🦴 ភ្ជាប់ឆ្អឹង ▾"),
    "Auto Bind Object": ("Auto Bind Object", "ភ្ជាប់វត្ថុស្វ័យប្រវត្តិ"),
    "Auto Flexi-Bind": ("Auto Flexi-Bind", "ភ្ជាប់បត់បែនស្វ័យប្រវត្តិ"),
    "Smart Dial": ("Smart Dial", "Smart Dial"),
    "Position %": ("Position %", "ទីតាំង %"),
}


def get_saved_language() -> str:
    val = str(QSettings("2DCartoonStudio", "App").value("language", LANG_EN_KM) or LANG_EN_KM)
    return val if val in (LANG_EN, LANG_KM, LANG_EN_KM) else LANG_EN_KM


def save_language(lang: str) -> None:
    if lang not in (LANG_EN, LANG_KM, LANG_EN_KM):
        lang = LANG_EN_KM
    QSettings("2DCartoonStudio", "App").setValue("language", lang)


def tr(key: str, lang: str | None = None) -> str:
    """Return translated string in 'en', 'km', or 'en_km' (English + ខ្មែរ)."""
    mode = lang or get_saved_language()
    en, km = _TRANSLATIONS.get(key, (key, key))
    if mode == LANG_EN:
        return en
    if mode == LANG_KM:
        return km
    return en if en == km else f"{en} ({km})"


def localize_text(src: str, lang: str | None = None) -> str:
    """Translate or format an existing UI string for 'en', 'km', or 'en_km'."""
    if not src:
        return src
    mode = lang or get_saved_language()

    # Preserve leading collapsible arrow ("▾ " / "▸ ") or leading spaces
    prefix = ""
    core = src
    if core.startswith(("▾ ", "▸ ")):
        prefix = core[:2]
        core = core[2:]

    def _fmt_pair(en: str, km: str, suffix: str = "") -> str:
        if mode == LANG_EN:
            return prefix + en + suffix
        if mode == LANG_KM:
            return prefix + km + suffix
        return prefix + (en if en == km else f"{en} ({km})") + suffix

    # 1. Exact match in _PHRASES
    if core in _PHRASES:
        en, km = _PHRASES[core]
        return _fmt_pair(en, km)

    # 2. Strip mnemonic '&', collapse extra internal spaces, and/or trailing ':' for matching
    clean = " ".join(core.replace("&", "").split())
    if clean in _PHRASES:
        en, km = _PHRASES[clean]
        return _fmt_pair(en, km)
    if clean.endswith(":") and clean[:-1] in _PHRASES:
        en, km = _PHRASES[clean[:-1]]
        return _fmt_pair(en, km, ":")

    # 3. Title pattern "<Known Prefix> — <Dynamic Name>" (e.g., "Bone Constraints — Bone 5")
    if " — " in core:
        left, right = core.split(" — ", 1)
        if left.strip() in _PHRASES:
            en, km = _PHRASES[left.strip()]
            return _fmt_pair(en, km, f" — {right}")

    # 4. Handle "English (Khmer)" bilingual pattern
    m = _BILINGUAL_PAREN_RE.match(core)
    if m:
        en_part = m.group(1).strip()
        km_part = m.group(2).strip()
        if mode == LANG_EN:
            return prefix + (en_part or km_part)
        if mode == LANG_KM:
            return prefix + km_part
        return prefix + f"{en_part} ({km_part})" if en_part else prefix + km_part

    return src


def _store_and_localize(obj, getter, setter, prop_name: str, mode: str) -> None:
    src = obj.property(prop_name)
    if src is None:
        src = getter()
        if not src:
            return
        obj.setProperty(prop_name, src)
    new_val = localize_text(str(src), mode)
    if getter() != new_val:
        setter(new_val)


def localize_widget_tree(root, lang: str | None = None) -> None:
    """Recursively localize all widgets, CollapsibleSections, tabs, menus, and actions under root."""
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (
        QAbstractButton,
        QComboBox,
        QDialog,
        QGroupBox,
        QLabel,
        QLineEdit,
        QMenu,
        QTabWidget,
        QWidget,
    )
    from src.ui.components.collapsible import CollapsibleSection

    mode = lang or get_saved_language()

    if isinstance(root, QDialog):
        _store_and_localize(root, root.windowTitle, root.setWindowTitle, "_i18n_title", mode)

    for sec in root.findChildren(CollapsibleSection):
        src = sec.property("_i18n_src")
        if src is None:
            src = sec._title_text
            sec.setProperty("_i18n_src", src)
        sec._title_text = localize_text(str(src), mode)
        sec._sync_title()

    for tw in root.findChildren(QTabWidget):
        srcs = tw.property("_i18n_tabs")
        if srcs is None or len(srcs) != tw.count():
            srcs = [tw.tabText(i) for i in range(tw.count())]
            tw.setProperty("_i18n_tabs", srcs)
        for i, s in enumerate(srcs):
            if i < tw.count():
                nv = localize_text(str(s), mode)
                if tw.tabText(i) != nv:
                    tw.setTabText(i, nv)

    for w in root.findChildren(QWidget):
        if isinstance(w, (QAbstractButton, QLabel)):
            # Skip CollapsibleSection header_btn (handled above)
            if w.objectName() == "CollapsibleHeader" and isinstance(w.parentWidget(), CollapsibleSection):
                continue
            _store_and_localize(w, w.text, w.setText, "_i18n_src", mode)
        elif isinstance(w, QGroupBox):
            _store_and_localize(w, w.title, w.setTitle, "_i18n_src", mode)
        elif isinstance(w, QLineEdit):
            _store_and_localize(w, w.placeholderText, w.setPlaceholderText, "_i18n_ph", mode)
        elif isinstance(w, QComboBox):
            srcs = w.property("_i18n_items")
            if srcs is None or len(srcs) != w.count():
                srcs = [w.itemText(i) for i in range(w.count())]
                w.setProperty("_i18n_items", srcs)
            for i, s in enumerate(srcs):
                if i < w.count():
                    nv = localize_text(str(s), mode)
                    if w.itemText(i) != nv:
                        w.setItemText(i, nv)
        elif isinstance(w, QMenu):
            _store_and_localize(w, w.title, w.setTitle, "_i18n_src", mode)

    for act in root.findChildren(QAction):
        if act.isSeparator() or act.menu() is not None:
            continue
        _store_and_localize(act, act.text, act.setText, "_i18n_src", mode)

    if isinstance(root, QWidget):
        root.setProperty("_i18n_applied_lang", mode)


_GLOBAL_I18N_FILTER = None


def install_global_i18n(app=None) -> None:
    """Install a lightweight Qt event filter so every QDialog/Popup/QMenu auto-translates on Show."""
    global _GLOBAL_I18N_FILTER
    from PySide6.QtCore import QEvent, QObject, Qt
    from PySide6.QtWidgets import QApplication, QDialog, QMenu, QWidget

    target_app = app or QApplication.instance()
    if target_app is None or _GLOBAL_I18N_FILTER is not None:
        return

    class _GlobalI18nEventFilter(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.Type.Show and isinstance(obj, QWidget):
                flags = obj.windowFlags()
                is_popup_or_dlg = isinstance(obj, (QDialog, QMenu)) or bool(
                    flags & (Qt.WindowType.Dialog | Qt.WindowType.Popup)
                )
                if is_popup_or_dlg:
                    cur_lang = get_saved_language()
                    if obj.property("_i18n_applied_lang") != cur_lang:
                        localize_widget_tree(obj, cur_lang)
            return False

    _GLOBAL_I18N_FILTER = _GlobalI18nEventFilter(target_app)
    target_app.installEventFilter(_GLOBAL_I18N_FILTER)


def apply_language(main_window, lang: str) -> None:
    """Persist language choice and update MainWindow + any open dialogs/widgets live."""
    from PySide6.QtWidgets import QApplication

    save_language(lang)
    install_global_i18n()
    if hasattr(main_window, "apply_language_texts"):
        main_window.apply_language_texts(lang)
    app = QApplication.instance()
    if app is not None:
        for w in app.topLevelWidgets():
            if w is not main_window and w.isVisible():
                localize_widget_tree(w, lang)
