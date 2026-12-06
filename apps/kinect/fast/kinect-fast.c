/* Horizon Kinect: toglie le attese di krfb-virtualmonitor (KDE). Si carica con LD_PRELOAD solo per quel
 * programma (apps/kinect/main.py); il pacchetto krfb di Ubuntu resta com'è.
 *
 * krfb guarda se lo schermo è cambiato ogni 50 ms e libvncserver, al primo giro, rimanda l'invio al
 * successivo (deferUpdateTime): al massimo 10 immagini al secondo, e il mouse in ritardo di 50-100 ms.
 * Qui: giro ogni 8 ms e nessun rinvio, né per le immagini né per il mouse. Corregge anche due difetti di
 * krfb: i bordi delle zone cambiate e il puntatore fermo nei movimenti solo orizzontali o verticali.
 *
 * Se un krfb futuro non usa più queste funzioni la libreria non fa niente e tutto funziona come prima.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <time.h>
#include <rfb/rfb.h>

#define KRFB_TICK 50
#define FAST_TICK 8

__attribute__((constructor)) static void init(void) {
    unsetenv("LD_PRELOAD");              /* non passa ai programmi avviati da krfb */
}

rfbScreenInfoPtr rfbGetScreen(int *argc, char **argv, int w, int h, int bits, int samples, int bytes) {
    rfbScreenInfoPtr (*real)(int *, char **, int, int, int, int, int) = dlsym(RTLD_NEXT, "rfbGetScreen");
    rfbScreenInfoPtr s = real(argc, argv, w, h, bits, samples, bytes);
    if (s) {
        s->deferUpdateTime = 0;
        s->deferPtrUpdateTime = 0;
    }
    return s;
}

/* krfb passa QRect::right() e bottom(), che sono compresi; libvncserver li vuole esclusi: senza il +1
 * l'ultima riga e l'ultima colonna di ogni zona cambiata restano vecchie (libvncserver taglia ai bordi). */
void rfbMarkRectAsModified(rfbScreenInfoPtr s, int x1, int y1, int x2, int y2) {
    void (*real)(rfbScreenInfoPtr, int, int, int, int) = dlsym(RTLD_NEXT, "rfbMarkRectAsModified");
    real(s, x1, y1, x2 + 1, y2 + 1);
}

/* QTimer::start(std::chrono::milliseconds): cambia solo il timer da 50 ms di krfb */
#define QTIMER_START _ZN6QTimer5startENSt6chrono8durationIlSt5ratioILl1ELl1000EEEE
void QTIMER_START(void *timer, long ms) {
    static void (*real)(void *, long);
    if (!real)
        real = dlsym(RTLD_NEXT, "_ZN6QTimer5startENSt6chrono8durationIlSt5ratioILl1ELl1000EEEE");
    real(timer, ms == KRFB_TICK ? FAST_TICK : ms);
}

/* krfb sposta il puntatore disegnato solo se cambiano sia x sia y (krfb_rfbSetCursorPosition: "||" al posto
 * di "&&"): in un movimento dritto resta fermo. Se una sola coordinata è diversa dall'ultima posizione mandata
 * dal dispositivo collegato (nell'ultimo secondo), lo portiamo lì. */
static void (*krfbPointer)(int, int, int, rfbClientPtr);
static int ptrX, ptrY;
static double ptrTime = -10;

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

static void onPointer(int buttons, int x, int y, rfbClientPtr cl) {
    ptrX = x;
    ptrY = y;
    ptrTime = now();
    krfbPointer(buttons, x, y, cl);
}

rfbBool rfbProcessNewConnection(rfbScreenInfoPtr s) {
    rfbBool (*real)(rfbScreenInfoPtr) = dlsym(RTLD_NEXT, "rfbProcessNewConnection");
    if (s->ptrAddEvent != onPointer) {
        krfbPointer = s->ptrAddEvent;
        s->ptrAddEvent = onPointer;
    }
    return real(s);
}

rfbBool rfbUpdateClient(rfbClientPtr cl) {
    static rfbBool (*real)(rfbClientPtr);
    rfbScreenInfoPtr s = cl->screen;
    if (!real)
        real = dlsym(RTLD_NEXT, "rfbUpdateClient");
    if ((s->cursorX == ptrX) != (s->cursorY == ptrY) && now() - ptrTime < 1) {
        LOCK(s->cursorMutex);
        s->cursorX = ptrX;
        s->cursorY = ptrY;
        UNLOCK(s->cursorMutex);
    }
    return real(cl);
}
