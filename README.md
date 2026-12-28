# TDMF\_Translation\_EN

Collaboration project to translate The Denpa Men Free into English.
This project contains an overview of fully translated, partly translated and yet-to-be-translated text files. Keep in mind that this project will expand and does not provide all existing text files currently. If you want to apply the patch on an emulator with LayeredFS support (e.g. Azahar) or a homebrewed Nintendo 3ds console, download the zip folder of the latest release (Version 0.3) called "TDMF Translation Patch V.0.3". Check online tutorials or the text document in the zip folder about LayeredFS on how to apply it on an emulator or homebrewed Nintendo 3DS console.

If you only want to apply the translation patch, you ONLY need to download the zip folder with the most current version. If you want to contribute to this project, it is recommended to read through the provided PDF tutorial to properly edit and translate text files. Links for the required tools can be found in the PDF tutorial. Keep in mind that tdmfscripteditor has various commands for different types of text files. These commands and their usage can be observed in IMPORTANT\_Notes.txt.

# Usage

Applying the translation patch described above will translate most in-game text when launching on an emulator or console. It will not affect anything outside of the game (e.g., Home-Menu-Title is not translated) as the patch will only overwrite Japanese text when running the game. Check the "howtoapply.txt" file within the zip folder also for additional information on how to improve the game experience.

# Contribute

To contribute to the translation project, contact TDMAmko via Discord or on GitHub to coordinate potential files for translation. For contribution, it is recommended that you have a profound knowledge of "The DENPA Men" series and have already played this entry before to provide enough context for a proper, sufficient translation. Japanese language proficiency is not required as the goal of this translation is to provide a localized version in the style of the previous translated games, not a translation that adheres to the Japanese context. Select the folder with the archive that contains the text you want to translate from the repository. Download the required tools for translation (see the list of tools used further down in the readme). Depending on the file, several tools may be required, but for most text files (ending with .dat), "tdmextractor" and "tdmfscripteditor" are sufficient.

# Used Tools

This is the list of tools used to translate the game's text:

* tdmfscripteditor (version 3.0)
* tdmextractor (version 1.5)
* DeepL
* Crow Translate
* Wexo's Toolbox
* EveryFileExplorer
* Ohana3DS-Rebirth
* Python3 and corresponding packages
* GIMP (texture editing)

# Currently untranslated

Huge portion of the game's text is already fully translated. Thus, the following list only contains parts of the game that are not translated yet:

* Story Stages 21-30 and corresponding Island Story Dialogue
* Extra Stages unlocked after Stage 24
* Following Event Stages: Continuous Battle Challenge, Denpa Coliseum, Monster Coliseum
* Descriptions for most equipment, plants, items, monsters (item descriptoins for items usable in battles and for healing are fully translated)
* Denpa Box Dialogue
* Unavailable Event Stages (New Year's Event, Collaboration Events...)
* Following Textures: Equip/Status Effects displayed in battles, Monster Type displayed in the museum, Evil/Holy Aura Display in the party menu \& museum, "Lucky Chance" animation, and other minor textures

# Contributors

Thanks to the following people contributing to the project:

* NerduMiner (developer of tdmfscripteditor and tdmextractor)
* Star (community member at the "The Digipelago" Discord server, translated the Title and Denpa Island Conversation, improved Denpa Names translation)
* "The Digipelago" and other Denpa Men themed Discord Servers and general English-speaking Denpa Men community for suggestions, feedback, and providing means of communication for Denpa related projects

# AI Disclosure

Following AI tools were used in this project:

* DeepL \& Google Translate: Translation of selected Japanese text to figure out meaning of the text, no automatic translation was performed, translated text was always double-checked and adapted to the actual context in-game
* Claude Code (GenAI): Troubleshooting \& generating Python Scripts as a temporary solution for currently non-repackable text \& texture files with openly available software, this impacts the translation of following text \& texture files:

  * Title Logo (current available software could not correctly repack into the corresponding SARC file)
  * "STAGE CLEAR" and "Retreat" textures (Ohana3DS-Rebirth sets the wrong formatting on replaced textures leading to texture errors when playing on Nintendo 3DS consoles)
  * Following Text Files: Denpa NPC Names (D84ACC00.dat in archive 2135000A), Gift Card Messages (campaignCodeLocal\_JP.bin in archive 2135000A)

Usage of GenAI is clearly marked in affected files. Generated Python Scripts are attached to the corresponding folders of the repository and free to use and check. No automated translation was executed. The developer of this project strongly supports retaining creative work (such as translation and texture editing) for humans and considers the use of GenAI as a tool to fix issues outside of the creative and general scope of the projects (such as coding and data analysis). To enable reuse, all generated scripts are provided so that others can also use the available tools and offer suggestions or alternativess.

