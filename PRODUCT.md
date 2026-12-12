# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

Inferred label: the device UI is an embedded Melis RTOS front end (800x480 resistive/capacitive touch, no browser). It is designed and previewed as static HTML/CSS and shipped as layout JSON plus PNG assets, so `web` is the closest platform value, not a literal description.

## Stack

Static HTML/CSS for design previews (decided with the owner). The shipped result is not web code: it is `appres/layout/**/*.json`, PNG images in `appres/img` and texts in `appres/lang`, edited with plain scripts. No framework.

## Users

One person, the owner, who drives a car with this 7" wireless CarPlay head unit. Situations: starting the car (the unit boots, the iPhone auto-connects and CarPlay takes over), glancing at it while driving, occasionally changing brightness, volume, audio source or settings while stopped. Other occupants may touch it. Used day and night, so it must stay legible in strong sun and not dazzle in the dark.

## Product Purpose

A personal, educational project: a VENBES wireless-CarPlay head unit (Allwinner F133, Melis RTOS) whose firmware the owner modifies. This surface is the unit's own home screen and system UI, visible only for a few seconds before CarPlay takes over and whenever the owner leaves CarPlay. Success: the home shows only what matters (Apple CarPlay and Android Auto first, everything else one swipe away), is calm and readable at a glance, and looks modern instead of cluttered.

## Positioning

A system UI redesigned by its owner for one car and one phone. It is not a product for sale, so there is no market position to defend.

## Operating Context

- Screen: 800x480 px, 7 inch, touch. Layouts are absolute-positioned JSON (`pos: x,y,w,h`); elements have fixed names that the existing code binds to behaviour.
- Cannot do without new code: new buttons with new behaviour, real blur or backdrop-filter, new animations. Can do: reposition, hide, resize and restyle existing elements, redraw every PNG, rewrite texts.
- Home currently has four swipeable pages of three cards, a 50 px top bar with about ten status icons plus date/time, and a left rail (brightness, volume, audio source, settings).
- Languages: English and Spanish only.
- Firmware files stay private (ignored folders). Design previews and scripts are fine to version.

## Capabilities and Constraints

- Confirmed with the owner: page 1 shows two large blocks (Apple CarPlay, Android Auto); page 2 is a typical app-launcher grid that opens by swiping, with Settings first and the remaining modes (Link, audio output/FM, Bluetooth, USB, SD, calendar, calculator, time/date) after it.
- Top bar: back and home on the left, date and time on the right in one continuous line, no status icons in the middle.
- Bottom dock (replaces the left rail): brightness, volume, audio source, settings.
- Fallback wallpaper: a fixed dark gradient; the user-chosen wallpaper stays available under a dark scrim.
- Boot screen: the owner's logo (white glyph on near-black, kept outside the repo).
- Undecided: final dock contents beyond the four items, whether the wallpaper setting keeps its own page, icon set details, and everything not on the home screen (settings, Bluetooth, audio, USB, SD, calendar, calculator, dialogs).

## Brand Commitments

- Binding look pinned by the owner: modern dark "glass" in the spirit of CarPlay, one electric-blue accent (`#0A84FF` family), near-black ground, simple and visual.
- The owner's logo (a local PNG, never committed) is the boot logo.

## Evidence on Hand

- Layout inventory: 84 JSON files in `appres/layout` (aoa, audio, bt, calculator, cpl, desktop, dialog, explorer, headbar, link, mir, movie, music, photo, setting, update) and 405 PNGs in `appres/img` (extracted copy, ignored).
- No real device screenshots yet. Any mockup text for connection state is placeholder.

## Product Principles

1. Show only what matters while driving; everything else is one gesture away.
2. Big targets and plain words: legible at arm's length, usable with a thumb in a moving car.
3. Calm dark surfaces, one accent used for the primary action and active state only.
4. Never lose a function: simplifying hides or relocates, it does not remove access.
5. Design inside what the system can render; do not promise effects the firmware cannot draw.

## Accessibility & Inclusion

Text contrast at least 4.5:1 (3:1 for large text), touch targets at least 64 px, no information carried by colour alone, no flashing or fast motion, readable in direct sunlight and not glaring at night.
