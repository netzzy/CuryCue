# CuryCue

Watch the intro video: [youtube.com/watch?v=kxGlQbHNec4](https://www.youtube.com/watch?v=kxGlQbHNec4)

1. **CuryCue**  
    Introduction  
    User Interface Basics  
    CuryCue Workflow  
    Adding Components and Parameters to CuryCue  
    Fixtures Mode  
    Edit Mode: Parameters and Cues Management  
    Show Mode: Cue Switching and Linked Cues  
2. **Content Preset System**  
    Architecture's overview   
    Routing system  
    Side Panel and Preset's Internal Timelines and UI widgets  

# Introduction

## Overview

CuryCue is a set of tools for TouchDesigner, focused on managing and controlling content during live performances, including theater performances, installations, and interactive multimedia content. Developed and used internally for several years, it's been battle-tested on multiple projects ([here](https://1101.media/solaris/) [here](https://1101.media/curiosity-opera/) [here](https://1101.media/flora-spiens/) [here](https://1101.media/wish-delivery-multimedia-performance/) [here](https://visualartists.ru/the-rose-of-the-world/)).

CuryCue is a cue-based control system designed specifically for use within Derivative TouchDesigner with logic inspired by QLab and lighting consoles. It organizes content into sequential cues. This simplifies handing the show over to operators unfamiliar with TouchDesigner, and it works well for shows with a clear sequence of events — where precise, timely scene transitions are crucial — as opposed to VJ-style performances or similar formats.

The core functionality was developed using Python & SQLite.

## CuryCue Logic and Functionality

In CuryCue, the cue list works like a lighting console's cue list. You have fixtures (in this case, TouchDesigner components or nodes) with a variety of parameters, and cues to store the parameter values. There's no need to store all parameters within each cue; you can simply record the modifications. The remaining parameters are inherited from prior cues. 

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F892d3d2c-82fe-4d8e-bbf3-6a9bfed92890%2FScreenshot_2023-04-19_230756.png?id=6a2ca6dc-82fe-4817-acbe-9dbbf0efbb53&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

# UI basics

## Layout

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Fa3d7742c-56e3-4820-b9bb-510b6ecf692a%2FUntitled.png?id=7f547135-7ed9-4539-b362-3e41c2e87b24&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

### Panels

You can turn on and off the panels you don't need in the View menu:

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F48a22e74-f7ab-47d1-97f1-54d6ecc99248%2FUntitled.png?id=58c3de6d-3d56-4409-b2d0-8ebfb7f97274&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

### File menu / Editing top menu

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F144633b1-85b8-4652-8716-a417437d06cf%2FUntitled.png?id=520dbcbd-0024-421b-8e58-f37d36535b2a&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

Besides saving your patch, the **File** menu lets you open and edit the menu settings file and the Python callbacks file to configure shortcuts and other convenient features for your specific project.

### Parameters export mode

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Ff75446ec-2269-4230-9077-eeb742fa6b42%2FUntitled.png?id=4261075e-00ad-40c4-a101-5c69f39f856b&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

CuryCue exports parameters in three ways: CHOP export (faster), direct value writing (reliable), or no export (useful for direct editing to fine-tune parameter combinations, then saving to cues and re-enabling export). Toggle with hotkey Left Ctrl/Shift + Tab.

> 💡 **Attention!** If everything went haywire, check your export mode, or try toggling export off and on.

# CuryCue workflow

In CuryCue there are three primary modes: **Show Mode**, **Edit Mode**, and **Fixture Mode**.  
These modes are designed to suit different phases of the production process. 

💡 **Shortcut to switch between Show/Edit Modes is CTRL+E**

1. **Show Mode**: This mode is designed for live performance or real-time cue triggering. In Show mode, users can only execute cues without making any changes to the cue list or individual cues. The interface is simplified, and the focus is on ensuring reliable, accurate cue triggering during the actual show. Key features of Show mode include:
   
   - Simplified interface for clean execution
   - Real-time cue triggering
   - Safe mode to prevent accidental changes during a performance
   - Access to the Side Panel (see the corresponding section for more information)

2. **Edit Mode**: This mode is designed for setting up, programming, and modifying cues and cue lists during planning and rehearsal phases of a project. In Edit Mode, users can create, edit, and delete cues, and adjust cue settings. Key features of Edit Mode include:
- Full access to all editing features and controls

- Ability to create, modify, and delete cues

- Customization of cue properties, such as target components, parameter names, values, and transition times
1. **Fixture Mode**: Manage components and parameters in CuryCue. 

Key features include:

- Overview of controlled components and parameters
- Edit component paths and names
- Customize parameter names
- Adjust default and fade values
- Delete components and parameters

---

Switching between Show Mode, Edit Mode and Fixture mode in CuryCue can be done through a dedicated menu:

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F8cb503b3-274b-4204-903a-42f32748084c%2FUntitled.png?id=4623ccd9-4efb-4542-bc3e-104c101d77f8&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

## 1. Adding Components and Parameters to CuryCue

Add parameters to CuryCue by:

1. Dragging and dropping components/parameters inside /project1/CuryCue COMP.
2. Dragging and dropping components/parameters onto the Head Pane in the UI.

**Important!** Add COMP/node first, then parameters.

Check import success in Fixture Mode.

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Fd17a5491-ece5-4347-b5a0-b787bce58fe0%2FUntitled.png?id=f779fa0a-496b-41da-9e1d-eac5024dbc72&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

## 2. Fixtures Mode

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F41c9ddb6-ab8b-43a6-91dc-3c5154066a75%2FUntitled.png?id=eb39a134-b34a-424b-8407-ab2f9d4ed214&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

## 3. Edit Mode

## Parameters management

The editor has four areas: a cue list on the left, a Component Selector panel on the middle right, a Parameter Editor on the top right, and a saved-parameters list on the bottom right for the selected cue. Choose components in the selector to view their parameters in the editor.

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Fbe6e8846-97d0-4ad3-b88c-2c9d331e67e8%2FUntitled.png?id=f3491f98-2098-4de6-a4d2-ec7ddcf0873e&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F80ca95be-7cf3-4d24-b1ec-8c43d50dfedf%2FUntitled.png?id=97e47a42-8440-46f6-ad81-27b310f9ee04&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F72278493-677d-4edc-ba83-249406b1176d%2FUntitled.png?id=61031fe5-dd5c-4bec-8808-97eef06a4a23&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

1. To save the current values, you need to select one or more parameters, right-click, and choose "Write Selected Fields to Cue.”
2. To modify a value, double-click on the parameter value (Val in DB) and enter the new value, then press the Enter or Tab key (*even if the parameter was not originally in the cue, it will be added*).

## Cues management

Creating a new cue can be done either by duplicating an existing cue or by creating a new one through the "Create New Blank Cue" dialog.

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F14ed8c44-d333-4ef4-bdf2-6ce2aeafcad6%2FUntitled.png?id=26b9f3d4-8585-4438-9018-df8453152720&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F3f97aa19-1530-42ad-873a-69c21c151a57%2FUntitled.png?id=4b0c28db-93cd-4400-bd1f-8dce09f4d64e&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

Cues are typically added by duplicating. Right-click on a cue and then select "Duplicate." *Note that adding cues is not possible in Show Mode!*

The same right-click menu sets a fixed row color for the cue (None, Red, Amber, Green, Blue, Violet). Colors help visually group sections of the score; they are pure UI metadata and never affect cue execution, exports, or parameter values. Duplicating a cue copies its color.

Older project databases are upgraded automatically on first open: CuryCue tracks its schema version inside the SQLite file and applies pending migrations after saving a backup copy next to the database (`*.before_migrate_*.db`).

## 4. Show mode

Show Mode allows only cue switching, editing cue names or memo fields, and enabling the Side Panel (from the View menu) if you are using the built-in Content Preset System. For more information about the Side Panel, see the Content Preset System section below. 

Switch cues using the Go button, mouse click, hotkeys Right Ctrl + Arrows, or by calling GoNextCue/GoPrevCue methods, e.g., op("/project1/CuryCue").GoNextCue().

The || column field links cues. Double-click to enter 0 or 1. When the longest fade finishes, the next cue triggers. 

The D column sets the cue's update mode. Double-click to enter 0 or 1: blank/0 is a regular Stored cue (inherits unchanged parameters from previous cues), 1 marks the cue DirectOnly — it executes only the parameters explicitly stored on that cue and leaves everything else untouched. Useful for targeted one-shot actions inside a running show.

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F50a8323e-7be7-422d-afcf-6b8e6af432b9%2FUntitled.png?id=fea0ef57-8bce-4627-8d42-671fcb41c13e&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

# Content Preset System

**CuryCue's** Content Preset System is a supplementary tool for specific tasks. You can use this system alongside core **CuryCue** functionality, or rely on your preferred content-management methods.

### **Here's an overview of the system architecture:**

1. Presets are stored in containers inside /project1/Content or op.vcont. Each preset container should have a "ContentPreset" tag.
   ![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F63b9dd8d-f3e1-49bf-bdf3-9dc41565277e%2FUntitled.png?id=86c2a419-0d50-423b-8bc6-4df414cf6aad&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=1160&userId=&cache=v2)
   ![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F60edc116-2d4e-4387-8518-7b0b136fb4b3%2FUntitled.png?id=6ac23650-9401-44d5-84b9-63cbc56ca712&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=1750&userId=&cache=v2)
2. Each preset container has an external layer (e.g., Scene1, Calibrate) and an internal layer with the same name as the external layer (e.g., Scene1/Scene1, Calibrate/Calibrate, and so on).
   ![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Fd4f663e6-65fe-4a8b-a793-571dfcaaac13%2FUntitled.png?id=07fadafd-e20c-49f0-ba5f-f26ffbdd001a&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=1530&userId=&cache=v2)
3. The external layer always cooks and has a set of standard custom parameters: Active, Active fade, and Arming type select .
4. The internal layer's cooking is disabled to save resources if Arming type = auto and Active fade = 0.
5. Whether the internal layer cooks is controlled by the **Active fade** parameter, while the editable **Active** parameter allows for the addition of extra filtering and other adjustments. The **Arming type** parameter switches between **auto** and **manual**, as users may want the internal layer to keep cooking. In such cases, the **Armed toggle** controls whether the internal layer cooks, and the **Active fade** parameter only manages the actual fading.
6. Everything that must cook constantly should be in the external layer, while everything that can stay un-cooked until initialization (controlled by Active/Active fade/Armed parameters) should be in the internal layer.
7. **When the Active fade parameter is greater than 0, the contents of the panel component within the internal layer (for example, Scene1/Scene1) will be displayed in the Side Panel.**
   ![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F44ff5f6b-d703-4d01-89de-9acc0cfea594%2FUntitled.png?id=decda901-3153-487c-8480-648d8e7b856b&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)
8. The *internal layer* can include a component called "**AnimationTimeControl**" that manages an internal timeline. If present, a widget for controlling and monitoring the preset's timeline will appear in both the Side Panel and the Head Panel of the user interface. For additional details, refer to the corresponding section in the documentation.
   ![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Ffbec8f79-be94-414b-966d-2c7d605f82e8%2FUntitled.png?id=7fcce119-35cd-452a-ba8c-6e12fbe122e7&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)
9. Inside every *internal layer*, there's a "**LocalPresetClass**" Text DAT that includes a Python class. This allows you to define any required actions during preset initialization, such as rewinding the timeline or resetting certain nodes. Implement them in the class constructor (`__init__`).
10. Within the **Content** container, a routing system gathers output nodes and routes them through composite nodes such as Composite TOP, Merge SOP, and Sequence CHOP. The main configuration for this system is called "**PresetsRoutingTable**." For more information, refer to the related section on Routing.

## Routing system

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F8becfe56-a7d1-4b34-bcea-827708cc31df%2FUntitled.png?id=fd606a69-73c3-4bbc-aa1e-b7dea6ef60fb&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=1690&userId=&cache=v2)

The routing algorithm in the Content Preset system works as follows:

1. In each container with the **ContentPreset** tag, a node search is performed using the name from the "Preset source" column.
2. If **Active fade** is enabled ( > 0), the path to the node is added to a string, which is then exported to the "**Composite par**" parameter of the "**Composite node.**"

For example, suppose there are two presets named **Scene1** and **Calibrate**. If both are Armed ( & **Active fade** > 0), and both have a **PROJ1_OUT** *TOP*, the parameter "**tops**" of the **PROJ1_COMP** node will be assigned a string: "*/project1/Content/Scene1/PROJ1_OUT /project1/Content/Calibrate/PROJ1_OUT*".

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Faff3d9ea-b6bb-4794-8664-14a6dac5ec4a%2FUntitled.png?id=3564bec4-8f6d-4ba3-b185-d61e336ee7e2&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

You can collect outputs from your presets with SOP, CHOPs, GEO comps, and more, depending on the architecture of your project. The routing system in the Content Preset system ensures an organized and efficient way to manage multiple output nodes across different presets.

## Side Panel and Preset’s Internal Timelines and UI widgets

![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2Fe9947955-c312-4119-b34a-8687aeb12038%2FUntitled.png?id=1c4115f8-85b9-461e-957d-26afd92c372b&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2)

While in Show Mode with the Side Panel displayed, each preset with an Active fade value greater than 0 appears as a panel containing:

1. The panel selected from the preset's *internal layer*. This is where your custom preset UI will be displayed. **Height, width**, and **Align Order** (*important when multiple presets are enabled*) will be inherited from the original panel within the preset's *internal layer*.  

2. A **time** widget, if your preset’s *internal layer* includes an **AnimationTimeControl**
   component.
   
   1. The widget displays the status (playing/standby), current time, current frame, and total duration.
   
   2. A red cursor moves within the widget to indicate playback progress.
      
      ![Untitled](https://mulberry-sole-9e5.notion.site/image/https%3A%2F%2Fs3-us-west-2.amazonaws.com%2Fsecure.notion-static.com%2F4dbd10c3-5005-43db-92d7-02e57eef04c1%2FUntitled.png?id=fa640a3a-9e95-4441-a029-06afed39b85f&table=block&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=1250&userId=&cache=v2)
      
      When hovering over this panel with the mouse cursor, the following **shortcuts** are available:
      
      1. Left + right mouse buttons: **rewind** to the beginning.
      2. Middle mouse button: **scrub** to a specific point in time.
      3. Left + middle mouse buttons: **toggle** between play and stop.

The Side Panel uses a fixed-pool implementation (`ContentSystemBarV2`): rows are prebuilt and bound to active presets, so activating content never creates or destroys UI operators on a cue frame. The `Contentbarmode` parameter on the side UI selects `v2` or `off`.

**Right-click** on an active preset's row to release that preset: its `Active` field fades to zero through the cue engine without changing the current cue or triggering linked cues.

# Engine Room

<img src="https://mulberry-sole-9e5.notion.site/image/attachment%3Af0b6bfed-d68b-44b3-bdfd-17ea857ba22d%3Aimage.png?table=block&id=380ea5f1-66e9-80ce-bbd2-d6e697644bae&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=1410&userId=&cache=v2&imgBuildSrc=requestProxiedImageUrl" align="left" width="360" alt="Engine Room">

Engine Room is an optional layer on top of the Content Preset System. It lets a heavy preset render inside an isolated TouchEngine process instead of the main TouchDesigner process, so a costly component can no longer stall your show. The rest of the show keeps seeing the same preset output — only the source of the picture changes, native or engine.

## The problem

Everything in TouchDesigner runs in a single process, so loading any reasonably large component causes stuttering — dropped frames, brief freezes, and similar hitches — because that work competes with the main render thread.

There are two common ways around this:

- Split the patch across several TouchDesigner processes that exchange data through Shared Memory (CHOP) and Syphon/Spout (TOP).
- Move the heavy work into TouchEngine.

TouchEngine is attractive because you don't have to keep several independent processes alive and in sync. Its catch is that a component is loaded from a baked `.tox`: once loaded you cannot edit it, and it is much harder to debug.

Running across processes is great in one respect — a lag in a sub-process does not slow the main process — but both approaches share the same real difficulty: organizing the data exchange with the isolated component, inbound and outbound.

## Why the strict contract

The single most important rule, and the one that shapes almost every design decision in Engine Room, is this:

> From inside an isolated component, no outside data is reachable.

A TouchEngine component cannot reach up into your project to read a CHOP, a parameter, or a file the way an ordinary nested COMP can. That is why Engine Room enforces a strict *contract* on how data may enter a preset and how it must leave it.

## The IO contract: lanes, TX and RX

Every value that crosses the preset boundary travels through a *lane*, and a lane is always a pair of nodes:

- a **transmitter**, `tx_<name>`, on the outer preset — you wire your data into this;
- a **receiver**, `rx_<name>`, inside the inner source — your render reads from this.

You own the transmitter wiring; the render only ever reads receivers (and local nodes). In Native mode the receiver reads the outer transmitter directly. In Engine mode the room carries the data across the process boundary and assigns the transport names itself — so never hardcode a Shared Memory or Syphon/Spout name.

There are three lane kinds, one per data type:

| kind | transport | outer `tx_` | inner `rx_` |
|------|-----------|-------------|-------------|
| `chop` | Shared Memory | `sharedmemoutCHOP` | `sharedmeminCHOP` |
| `top` | Syphon / Spout | `syphonspoutoutTOP` | `syphonspoutinTOP` |
| `dat` | local select | `nullDAT` | `selectDAT` → `../tx_dat` |

### The ENGINE_IN and ENGINE_OUT tables

A preset's whole contract lives in two tables on its outer container.

**ENGINE_IN** — one row per input lane, columns `name transmitter receiver kind required`:

- `name` — your label for the lane;
- `transmitter` / `receiver` — the two endpoint nodes (`tx_<name>` / `rx_<name>`);
- `kind` — `chop`, `top`, or `dat`;
- `required` — `1` makes activation wait until that input carries data, `0` is optional.

**ENGINE_OUT** — one row per output, columns `route source_node kind required`:

- `route` — for a TOP output this must match a route name in `PresetsRoutingTable`; protocol outputs use their own name (such as `status`);
- `source_node` — the inner node the tox exposes for that route.

The **Add CHOP / DAT / TOP input** buttons each create a single, fixed lane (named `chop`, `top`, `dat`); **Add Timeline IO** and **Add Output Lane** add the timeline and routed-output rows. That covers the common case. For anything beyond it — a second CHOP stream, several TOP inputs, a renamed lane — add the rows to `ENGINE_IN` / `ENGINE_OUT` by hand with distinct names, and the scaffolding builds the matching `tx_`/`rx_` pair for each. The tables are the source of truth; the buttons are just a shortcut.

## How it works

![Engine Room workflow](https://mulberry-sole-9e5.notion.site/image/attachment%3A5b97a4e6-72a0-41a2-8dfb-f5f809678f89%3Aimage.png?table=block&id=380ea5f1-66e9-8018-b219-c8f31cf7f989&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=720&userId=&cache=v2&imgBuildSrc=requestProxiedImageUrl)

Engine Room sits on top of the Content Preset System, and the basic workflow is:

1. Build your patch in the inner content container, exactly as you normally would.
2. Route every input and output through a dedicated *lane* — one per CHOP, TOP, or DAT stream.
3. All data from outside the preset enters only through those lanes.
4. Any UI that should appear in the side-panel widget lives in a separate `PRESET_UI` container, not inside the inner preset.
5. Press **Save Engine Tox** on the preset's **EngineRoom** page.
6. Switch the preset's **Render Mode** from **Native** to **Engine Room**.
7. The preset runs in Engine Room exactly as it did in Native mode.

Behind the scenes, the engine's picture returns to the outer preset just before its normal fade and output, so your routing and the rest of the show never need to know whether the frame came from the main process or from an engine. The core idea: you debug in Native mode and move to Engine with a single button.

![Engine Room native and engine modes](https://mulberry-sole-9e5.notion.site/image/attachment%3A8c9be4dc-9f19-4679-9a1f-fbda06f2ef3e%3Aimage.png?table=block&id=380ea5f1-66e9-8085-8c3a-dc339e5e6bcf&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=1410&userId=&cache=v2&imgBuildSrc=requestProxiedImageUrl)

## Adapting an existing preset

1. On the **EngineRoom** container, open the **Setup** page, select your preset, and press **Set Up Selected Preset**. This adds the required scaffolding to the preset, with output lanes only.
2. To add lanes for control data coming from outside, press **Add CHOP / DAT / TOP input** on the **EngineRoom** page. If your preset uses an internal timeline, press **Add Timeline IO**.
3. Make sure nothing inside your preset reads data from above its own level. References such as `../../` are strictly forbidden — they work only in Native mode. Isolate every external dependency and route it through a lane.
4. Press **Save Engine Tox**. Either the component saves, or an `ENGINE_VALIDATION` table appears on the preset's outer container listing the problems (escaping references, and so on). Fix them and try again.
5. Switch **Render Mode** to **Engine Room**.
6. Enjoy.

## Timeline-driven presets

Realtime-generative presets keep their own clock inside the engine and simply play. Timeline-driven presets — anything with a playhead, an `AnimationTimeControl`, or a movie that must seek to an exact frame — need their timeline to cross the process boundary.

Press **Add Timeline IO** on the preset's **EngineRoom** page. It adds a timeline input lane and a status output, so the side-panel time widget (play state, current time, length, scrub) keeps working and seeking stays repeatable. Decide which class a preset belongs to before you save its tox.

## Initialization (`PRESET_INIT`)

To make a preset start clean every time — reset feedback buffers, rewind the timeline, set play — add a Text DAT named `PRESET_INIT` at the root of the inner source. It implements two hooks:

- `onActivate(context)` — runs on every activation
- `onRelease(context)` — runs on every deactivation

The same module runs in both modes: in Native mode CuryCue runs it in the main process, in Engine mode the host runs it inside TouchEngine. You author the init once, debug it in Native, and trust it in Engine. Use local references only — the boundary rule applies here too.

## Preset UI (`PRESET_UI`)

Panel widgets cannot live inside the engine source: in Engine mode that source is exported to a tox and parked, so its panels are dead in the main process. Put host-side controls in a separate `PRESET_UI` container instead.

Press **Create Preset UI** on the preset's **EngineRoom** page to create it. It is a sibling of the inner source (not part of the exported tox) and keeps cooking in the main process while the engine renders. Its controls should write to the outer preset's custom parameters; route those values into the engine through the input lanes when the render needs them. If a preset has no `PRESET_UI`, the side panel falls back to the inner content panel, as before.

## The Engine Room container

![Engine Room container](https://mulberry-sole-9e5.notion.site/image/attachment%3A8b810158-ba23-4cd9-a931-5f057d6103fa%3Aimage.png?table=block&id=380ea5f1-66e9-804a-b563-d130b2d8abd6&spaceId=f21a68da-c563-4b77-b77e-738b4bcf61fc&width=2000&userId=&cache=v2&imgBuildSrc=requestProxiedImageUrl)

The **EngineRoom** container holds the Engine COMPs — the slots that run presets. How many you need depends on your project and your CPU; you set the count on the **EngineRoom** page with **Slot Count** and **Apply Slot Count**. Engine Room ships disabled — no slots are created until you apply a slot count, so until then no TouchEngine process starts.

Slots are assigned automatically: an activating engine preset claims whichever slot is free — you don't pick one. Each active preset holds one slot, so you can run at most as many engine presets at once as you have slots. If every slot is taken, the next engine preset has nowhere to render: its output stays black, and it is *not* quietly run natively. Size **Slot Count** for the most engine presets you expect to be active at the same time.

## The persistent engine host

Bringing up an Engine COMP is slow — loading a TouchEngine component takes roughly ten to twenty seconds. Doing that on every preset switch would make Engine Room unusable for live cueing. So each slot loads one small, permanent *host* tox at startup and keeps it running; the host swaps the heavier preset toxes inside itself, without ever reloading the Engine COMP. It's like a media player you leave open: you don't relaunch the app to open another file, so preset switching stays fast and the slot's wiring to the main process stays stable.

## The widget badge and engine windows

When an engine preset is active, its side-panel widget shows a **TEG `<n>`** badge — the number of the engine slot rendering it. A native preset shows no badge.

A preset can also open its own window straight from the engine. If its inner source contains a window COMP named `ENGINE_WINDOW`, the widget shows a **WIN** cell; click it to open that window in the engine process. The outer preset mirrors the window's details on a read-only **EngineWindow** page.

[Evgeniy Afonin](https://afonin.media) 
[Curiosity Media Lab](https://afonin.media)
