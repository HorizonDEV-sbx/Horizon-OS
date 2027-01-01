// Orizzonte: le finestre ridotte scendono sotto la linea e il mare (horizon-shell, livello "Top") le copre.
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";

const SCALE = 0.28;

class Orizzonte {
    constructor() {
        effect.configChanged.connect(() => this.load());
        effect.animationEnded.connect(w => this.done(w));
        effects.windowAdded.connect(w => { this.follow(w); this.born(w); });
        effects.windowClosed.connect(w => this.close(w));
        for (const w of effects.stackingOrder) {
            this.follow(w);
        }
        this.load();
    }
    load() {
        this.ms = animationTime(340);
    }
    follow(w) {
        w.minimizedChanged.connect(() => w.minimized ? this.sink(w) : this.rise(w));
    }
    // Solo le finestre vere: niente menu, suggerimenti, pannelli o schermata di blocco
    mine(w) {
        return !effects.hasActiveFullScreenEffect && this.ms > 0 && w.managed && (w.normalWindow || w.dialog)
            && !w.popupWindow && !w.lockScreen && !w.outline && !String(w.windowClass).includes("horizon-shell");
    }
    // Il punto sotto la linea, all'altezza dell'icona nel dock; senza icona si scende in verticale
    below(w) {
        const g = w.geometry, s = w.screen ? w.screen.geometry : effects.virtualScreenGeometry, i = w.iconGeometry;
        const cx = i && i.width > 0 ? i.x + i.width / 2 : g.x + g.width / 2;
        return { value1: cx - (g.x + g.width / 2), value2: s.y + s.height + g.height * SCALE / 2 - (g.y + g.height / 2) };
    }
    role(w, on) {
        w.setData(Effect.WindowForceBlurRole, on ? true : null);
        w.setData(Effect.WindowForceBackgroundContrastRole, on ? true : null);
    }
    stop(w) {
        for (const k of ["orSink", "orRise"]) {
            if (w[k]) {
                cancel(w[k]);
                delete w[k];
            }
        }
    }
    done(w) {
        this.role(w, false);
    }
    sink(w) {
        if (!this.mine(w)) return;
        if (w.orRise && redirect(w.orRise, Effect.Backward)) return;
        this.stop(w);
        this.role(w, true);
        w.orSink = animate({
            window: w, duration: this.ms, curve: QEasingCurve.InQuad, keepAlive: false,
            animations: [
                { type: Effect.Translation, from: { value1: 0, value2: 0 }, to: this.below(w) },
                { type: Effect.Scale, from: 1, to: SCALE }
            ]
        });
    }
    rise(w, slow) {
        if (!this.mine(w)) return;
        if (w.orSink && redirect(w.orSink, Effect.Forward)) return;
        this.stop(w);
        this.role(w, true);
        w.orRise = animate({
            window: w, duration: this.ms * (slow ? 1.25 : 1.1), curve: QEasingCurve.OutCubic,
            animations: [
                { type: Effect.Translation, from: this.below(w), to: { value1: 0, value2: 0 } },
                { type: Effect.Scale, from: SCALE, to: 1 }
            ]
        });
    }
    born(w) {
        if (w.visible && !w.transient && !effect.isGrabbed(w, Effect.WindowAddedGrabRole)) this.rise(w, true);
    }
    close(w) {
        if (!this.mine(w) || !w.visible || w.skipsCloseAnimation || effect.isGrabbed(w, Effect.WindowClosedGrabRole)) return;
        this.stop(w);
        this.role(w, true);
        animate({
            window: w, duration: this.ms * 0.6, curve: QEasingCurve.InQuad,
            animations: [{ type: Effect.Scale, to: 0.92 }, { type: Effect.Opacity, to: 0 }]
        });
    }
}

new Orizzonte();
