// What Voxtide needs from macOS and cannot get through Python or Tk.
//
// Pictures   Tk draws its own pictures with one dot per point, which looks soft on today's screens. The image type
//            "voxtide" hands every dot of a picture to the screen.
// Window     The page reaches up to the top edge. Only the three round buttons of macOS lie on it.
// Files      Whatever is held over the window or dropped onto it.
// Clock      Strikes once for every picture of the screen.
// Veil       The old page lies on top of the new one and pours away behind a wave.
//
// src/mac.py is the only place that calls these functions, always from the main thread. vt_beat and vt_rest may be
// called from any thread. Whatever changes a window or a picture is done by the Tcl command "voxtide" at the end:
// macOS may answer such a change at once, and then Tk runs Python, which only works from inside one of Tk's commands.
// Build it with mac/build.sh.

#import <Carbon/Carbon.h>
#import <Cocoa/Cocoa.h>
#import <CoreText/CoreText.h>
#import <CoreVideo/CoreVideo.h>
#import <QuartzCore/QuartzCore.h>
#import <objc/message.h>
#import <objc/runtime.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdbool.h>

#pragma clang diagnostic ignored "-Wdeprecated-declarations"

#define API __attribute__((visibility("default")))

static CGColorSpaceRef colors(void) {
    static CGColorSpaceRef space;
    if (!space) space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    return space;
}

#pragma mark Tk

// The start of Tk's record of a window or an off-screen picture, as in macosx/tkMacOSXInt.h of Tk 8.6.
typedef struct Place {
    void *window, *view;
    CGContextRef context;
    int left, top;  // Inside the whole window.
    CGSize size;
    HIShapeRef seen, seen_above, drawn;
    int references;
    struct Place *whole;
    CGFloat fill[4];
    int flags;
} Place;

enum { CLIP_INVALID = 0x02, PIXMAP = 0x10 };

typedef struct ImageType {
    const char *name;
    int (*create)(void *, const char *, int, void *const[], const struct ImageType *, void *, void **);
    void *(*get)(void *, void *);
    void (*display)(void *, void *, Place *, int, int, int, int, int, int);
    void (*release)(void *, void *);
    void (*delete)(void *);
    void *print;
    struct ImageType *next;
    char *reserved;
} ImageType;

static void (*tk_image_changed)(void *, int, int, int, int, int, int);
static void *(*tk_view)(Place *);

static NSWindow *window_of(Place *place) {
    return tk_view && place ? ((__bridge NSView *)tk_view(place)).window : nil;
}

#pragma mark Pictures

typedef struct Sharp {
    void *model;
    char *name;
    CGImageRef image;
    uint8_t *dots;  // Belong to the image.
    int wide, tall;
    double fine;  // Dots per point.
    bool solid;
    struct Sharp *next;
} Sharp;

static Sharp *pictures;

static void let_go(void *info, const void *data, size_t size) { free((void *)data); }

static Sharp *find(const char *name) {
    for (Sharp *one = pictures; one; one = one->next)
        if (!strcmp(one->name, name)) return one;
    return NULL;
}

static int points(int dots, double fine) { return (int)ceil(dots / fine - .001); }

static CGImageRef image_from(uint8_t *dots, int wide, int tall, bool solid) {
    size_t size = (size_t)wide * tall * 4;
    CGDataProviderRef source = CGDataProviderCreateWithData(NULL, dots, size, let_go);
    CGBitmapInfo form = kCGBitmapByteOrder32Little | (solid ? kCGImageAlphaNoneSkipFirst : kCGImageAlphaPremultipliedFirst);
    CGImageRef image = CGImageCreate(wide, tall, 8, 32, (size_t)wide * 4, colors(), form, source, NULL, false, kCGRenderingIntentDefault);
    CGDataProviderRelease(source);
    return image;
}

static void take(Sharp *one, uint8_t *dots, int wide, int tall) {
    if (one->image) CGImageRelease(one->image);
    one->dots = dots;
    one->wide = wide;
    one->tall = tall;
    one->image = image_from(dots, wide, tall, one->solid);
}

static int create(void *interp, const char *name, int count, void *const options[], const ImageType *type, void *model, void **data) {
    Sharp *one = calloc(1, sizeof(Sharp));
    one->model = model;
    one->name = strdup(name);
    one->fine = 1;
    one->next = pictures;
    pictures = one;
    *data = one;
    return 0;
}

static void *get(void *tkwin, void *data) { return data; }

static void release(void *data, void *display) {}

static void forget(void *data) {
    for (Sharp **one = &pictures; *one; one = &(*one)->next)
        if (*one == data) {
            Sharp *gone = *one;
            *one = gone->next;
            if (gone->image) CGImageRelease(gone->image);
            free(gone->name);
            free(gone);
            return;
        }
}

static void display(void *data, void *unused, Place *place, int from_x, int from_y, int wide, int tall, int x, int y) {
    Sharp *one = data;
    if (!one->image || wide <= 0 || tall <= 0) return;
    CGContextRef context = place->context;
    CGFloat high;
    if (place->flags & PIXMAP) {
        if (!context) return;
        high = place->size.height;
    } else {
        NSView *view = (__bridge NSView *)tk_view(place);
        if (!view) return;
        high = view.bounds.size.height;
        if (view != NSView.focusView) {  // Not its turn. The window draws this part again in a moment.
            NSRect part = NSMakeRect(place->left + x, high - (place->top + y + tall), wide, tall);
            ((void (*)(id, SEL, NSRect))objc_msgSend)(view, @selector(addTkDirtyRect:), part);
            return;
        }
        context = NSGraphicsContext.currentContext.CGContext;
        if (!context) return;
    }
    CGContextSaveGState(context);
    CGAffineTransform turned = CGAffineTransformMake(1, 0, 0, -1, 0, high);  // Tk counts from the top.
    CGContextConcatCTM(context, turned);
    HIShapeRef clip = place->flags & PIXMAP ? NULL : place->drawn ? place->drawn : place->seen;
    if (clip) {
        CGRect box;
        HIShapeGetBounds(clip, &box);
        if (HIShapeIsRectangular(clip)) {
            CGContextClipToRect(context, box);
        } else {
            HIShapeReplacePathInCGContext(clip, context);
            CGContextEOClip(context);
        }
    }
    int left = place->left + x, top = place->top + y;
    CGContextClipToRect(context, CGRectMake(left, top, wide, tall));
    CGContextConcatCTM(context, turned);
    double pw = one->wide / one->fine, ph = one->tall / one->fine;
    double scale = fabs(CGContextGetCTM(context).a);
    CGContextSetInterpolationQuality(context, fabs(scale - one->fine) < .01 ? kCGInterpolationNone : kCGInterpolationHigh);
    if (one->solid) CGContextSetBlendMode(context, kCGBlendModeCopy);
    CGContextDrawImage(context, CGRectMake(left - from_x, high - (top - from_y) - ph, pw, ph), one->image);
    CGContextRestoreGState(context);
}

static ImageType voxtide = {.name = "voxtide", .create = create, .get = get, .display = display, .release = release, .delete = forget};

static void (*tk_add_type)(ImageType *);
static void *(*tcl_command)(void *, const char *, int (*)(void *, void *, int, const char *[]), void *, void *);
static void (*tcl_answer)(void *, char *, void *);

// `tkinter` is the library Python's tkinter was loaded from. Tk's own functions are found through it.
API int vt_knows(void *tkinter) {
    tk_add_type = dlsym(tkinter, "Tk_CreateImageType");
    tk_image_changed = dlsym(tkinter, "Tk_ImageChanged");
    tk_view = dlsym(tkinter, "TkMacOSXGetRootControl");
    tcl_command = dlsym(tkinter, "Tcl_CreateCommand");
    tcl_answer = dlsym(tkinter, "Tcl_SetResult");
    return tk_add_type && tk_image_changed && tk_view && tcl_command && tcl_answer;
}

// All dots of a picture: blue, green, red, alpha, with the colors already multiplied by the alpha.
static int do_picture(const char *name, const void *data, int wide, int tall, double fine, int solid) {
    Sharp *one = find(name);
    if (!one) return 0;
    uint8_t *dots = malloc((size_t)wide * tall * 4);
    if (!dots) return 0;
    memcpy(dots, data, (size_t)wide * tall * 4);
    one->fine = fine;
    one->solid = solid;
    take(one, dots, wide, tall);
    int w = points(wide, fine), h = points(tall, fine);
    tk_image_changed(one->model, 0, 0, w, h, w, h);
    return 1;
}

// A new part for a picture that has its size already.
static int do_patch(const char *name, const void *data, int x, int y, int wide, int tall) {
    Sharp *one = find(name);
    if (!one || !one->image || x < 0 || y < 0 || x + wide > one->wide || y + tall > one->tall) return 0;
    size_t size = (size_t)one->wide * one->tall * 4, row = (size_t)wide * 4;
    uint8_t *dots = malloc(size);
    if (!dots) return 0;
    memcpy(dots, one->dots, size);
    for (int line = 0; line < tall; line++)
        memcpy(dots + ((size_t)(y + line) * one->wide + x) * 4, (const uint8_t *)data + line * row, row);
    take(one, dots, one->wide, one->tall);
    int left = (int)(x / one->fine), top = (int)(y / one->fine);
    tk_image_changed(one->model, left, top, points(x + wide, one->fine) - left, points(y + tall, one->fine) - top, points(one->wide, one->fine), points(one->tall, one->fine));
    return 1;
}

#pragma mark Clock

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t turn = PTHREAD_COND_INITIALIZER;
static CVDisplayLinkRef link_;
static unsigned long strikes;
static double period = 1 / 60.;

static CVReturn strike(CVDisplayLinkRef link, const CVTimeStamp *now, const CVTimeStamp *then, CVOptionFlags in, CVOptionFlags *out, void *data) {
    pthread_mutex_lock(&lock);
    strikes++;
    if (then->videoTimeScale > 0 && then->videoRefreshPeriod > 0) period = (double)then->videoRefreshPeriod / then->videoTimeScale;
    pthread_cond_broadcast(&turn);
    pthread_mutex_unlock(&lock);
    return kCVReturnSuccess;
}

// Waits for the next picture of the screen. Returns the seconds between two pictures, or 0 if the screen did not answer.
API double vt_beat(void) {
    if (!link_ && CVDisplayLinkCreateWithActiveCGDisplays(&link_) == kCVReturnSuccess) CVDisplayLinkSetOutputCallback(link_, strike, NULL);
    if (!link_) return 0;
    if (!CVDisplayLinkIsRunning(link_)) CVDisplayLinkStart(link_);
    struct timespec longest = {0, 60 * 1000 * 1000};
    pthread_mutex_lock(&lock);
    unsigned long before = strikes;
    int late = 0;
    while (before == strikes && !late) late = pthread_cond_timedwait_relative_np(&turn, &lock, &longest);
    double result = late ? 0 : period;
    pthread_mutex_unlock(&lock);
    return result;
}

// Nothing moves. The clock does not have to keep the processor awake.
API void vt_rest(void) {
    if (link_ && CVDisplayLinkIsRunning(link_)) CVDisplayLinkStop(link_);
}

#pragma mark Window and files

static NSMapTable<NSWindow *, NSArray *> *held, *fallen;

static NSArray *files_in(id<NSDraggingInfo> info) {
    NSArray *found = [info.draggingPasteboard readObjectsForClasses:@[NSURL.class] options:@{NSPasteboardURLReadingFileURLsOnlyKey: @YES}];
    NSMutableArray *result = [NSMutableArray array];
    for (NSURL *one in found)
        if (one.path) [result addObject:one.path];
    return result;
}

static NSDragOperation entered(NSView *self, SEL name, id<NSDraggingInfo> info) {
    NSArray *files = files_in(info);
    if (!files.count) return NSDragOperationNone;
    [held setObject:files forKey:self.window];
    return NSDragOperationCopy;
}

static NSDragOperation moved(NSView *self, SEL name, id<NSDraggingInfo> info) {
    return [held objectForKey:self.window] ? NSDragOperationCopy : NSDragOperationNone;
}

static void left(NSView *self, SEL name, id info) { [held removeObjectForKey:self.window]; }

static BOOL prepared(NSView *self, SEL name, id info) { return YES; }

static BOOL performed(NSView *self, SEL name, id<NSDraggingInfo> info) {
    NSArray *files = files_in(info);
    [held removeObjectForKey:self.window];
    if (files.count) [fallen setObject:files forKey:self.window];
    return files.count > 0;
}

static int do_accept(Place *place) {
    NSWindow *window = window_of(place);
    if (!window) return 0;
    if (!held) {
        held = [NSMapTable weakToStrongObjectsMapTable];
        fallen = [NSMapTable weakToStrongObjectsMapTable];
        Class view = window.contentView.class;
        class_addMethod(view, @selector(draggingEntered:), (IMP)entered, "Q@:@");
        class_addMethod(view, @selector(draggingUpdated:), (IMP)moved, "Q@:@");
        class_addMethod(view, @selector(draggingExited:), (IMP)left, "v@:@");
        class_addMethod(view, @selector(draggingEnded:), (IMP)left, "v@:@");
        class_addMethod(view, @selector(prepareForDragOperation:), (IMP)prepared, "c@:@");
        class_addMethod(view, @selector(performDragOperation:), (IMP)performed, "c@:@");
    }
    [window.contentView registerForDraggedTypes:@[NSPasteboardTypeFileURL]];
    return 1;
}

static NSMutableData *answer;

static const char *say(id thing) {
    answer = [NSMutableData dataWithData:[NSJSONSerialization dataWithJSONObject:thing options:0 error:nil]];
    [answer appendBytes:"" length:1];
    return answer.bytes;
}

// Files as a JSON list. what = 0: held over the window, NULL if nothing is held. 1: dropped since the last call.
API const char *vt_files(Place *place, int what) {
    NSWindow *window = window_of(place);
    NSMapTable *table = what ? fallen : held;
    NSArray *files = window ? [table objectForKey:window] : nil;
    if (!files) return NULL;
    const char *result = say(files);
    if (what) [table removeObjectForKey:window];
    return result;
}

// Tests drop files without a hand.
API void vt_pretend(Place *place, const char *path, int what) {
    NSWindow *window = window_of(place);
    if (!window || !held) return;
    if (what == 0) [held setObject:@[@(path)] forKey:window];
    if (what == 1) {
        [held removeObjectForKey:window];
        [fallen setObject:@[@(path)] forKey:window];
    }
    if (what == 2) [held removeObjectForKey:window];
}

static NSEvent *pressed;  // The last time the button went down. Tk handles it a little later.

static int do_dress(Place *place, double red, double green, double blue) {
    static id listener;
    NSWindow *window = window_of(place);
    if (!window) return 0;
    if (!listener)
        listener = [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskLeftMouseDown handler:^NSEvent *(NSEvent *event) {
            pressed = event;
            return event;
        }];
    window.titlebarAppearsTransparent = YES;
    window.titleVisibility = NSWindowTitleHidden;
    window.tabbingMode = NSWindowTabbingModeDisallowed;
    window.appearance = [NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];
    window.colorSpace = NSColorSpace.sRGBColorSpace;  // The same colors as in Tk, so no picture stands out from its page.
    window.backgroundColor = [NSColor colorWithSRGBRed:red green:green blue:blue alpha:1];
    if (!(window.styleMask & NSWindowStyleMaskFullSizeContentView)) window.styleMask |= NSWindowStyleMaskFullSizeContentView;
    return 1;
}

// Dots per point where this window is, or on the finest screen when there is no window yet.
API double vt_fine(Place *place) {
    NSWindow *window = window_of(place);
    if (window) return window.backingScaleFactor;
    CGDirectDisplayID screens[16];
    uint32_t count = 0;
    double finest = 1;
    CGGetActiveDisplayList(16, screens, &count);  // Asking AppKit here would start the app before Tk can.
    for (uint32_t index = 0; index < count; index++) {
        CGDisplayModeRef mode = CGDisplayCopyDisplayMode(screens[index]);
        if (!mode) continue;
        size_t wide = CGDisplayModeGetWidth(mode);
        if (wide) finest = MAX(finest, (double)CGDisplayModeGetPixelWidth(mode) / wide);
        CGDisplayModeRelease(mode);
    }
    return finest;
}

// The way a finger moved on the touchpad since the last call, in points. Returns 0 for a wheel with clicks, whose way Tk tells.
API int vt_wheel(double way[1]) {
    static double gone;
    static NSTimeInterval last;
    static bool exact;
    static id listener;
    if (!listener) {
        listener = [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskScrollWheel handler:^NSEvent *(NSEvent *event) {
            if (event.timestamp - last > .15) gone = 0;  // Nobody asked for the way before, so it was over a place that does not roll.
            last = event.timestamp;
            exact = event.hasPreciseScrollingDeltas;
            gone = exact ? gone + event.scrollingDeltaY : 0;
            return event;
        }];
        NSEvent *now = NSApp.currentEvent;  // The one that is being handled came before the listener.
        if (now.type == NSEventTypeScrollWheel && now.hasPreciseScrollingDeltas) {
            exact = true;
            gone = now.scrollingDeltaY;
        }
    }
    way[0] = gone;
    gone = 0;
    return exact;
}

// what = 0: move the window with the pointer that just went down. 1: zoom. 2: into the Dock.
static void do_window(Place *place, int what) {
    NSWindow *window = window_of(place);
    if (what == 0 && pressed.window == window && NSEvent.pressedMouseButtons & 1) [window performWindowDragWithEvent:pressed];
    if (what == 1) [window performZoom:nil];
    if (what == 2) [window performMiniaturize:nil];
}

static void do_front(void) { [NSApp activateIgnoringOtherApps:YES]; }

#pragma mark Veil

static CGImageRef look(NSView *view, double x, double y, double wide, double tall, double fine) {
    int w = (int)lround(wide * fine), h = (int)lround(tall * fine);
    CGContextRef context = CGBitmapContextCreate(NULL, w, h, 8, 0, colors(), kCGBitmapByteOrder32Little | kCGImageAlphaNoneSkipFirst);
    if (!context) return NULL;
    CGContextScaleCTM(context, fine, fine);
    CGContextTranslateCTM(context, -x, -(view.bounds.size.height - y - tall));
    [view.layer renderInContext:context];
    CGImageRef result = CGBitmapContextCreateImage(context);
    CGContextRelease(context);
    return result;
}

// The dots of a part of the window as it looks now, as blue, green, red and a byte without meaning.
static int do_look(Place *place, double x, double y, double wide, double tall, double fine, void *out, long size) {
    NSWindow *window = window_of(place);
    if (!window) return 0;
    CGImageRef image = look(window.contentView, x, y, wide, tall, fine);
    if (!image) return 0;
    size_t w = CGImageGetWidth(image), h = CGImageGetHeight(image);
    int good = 0;
    if ((long)(w * h * 4) <= size) {
        CGContextRef context = CGBitmapContextCreate(out, w, h, 8, w * 4, colors(), kCGBitmapByteOrder32Little | kCGImageAlphaNoneSkipFirst);
        CGContextSetBlendMode(context, kCGBlendModeCopy);
        CGContextDrawImage(context, CGRectMake(0, 0, w, h), image);
        CGContextRelease(context);
        good = 1;
    }
    CGImageRelease(image);
    return good;
}

@interface Veil : NSObject
@property CALayer *holder, *page, *light;
@property CAShapeLayer *shape;
@property double wide, tall, fine;
@end
@implementation Veil
@end

static NSMutableDictionary<NSNumber *, Veil *> *veils;

static void quietly(void (^work)(void)) {
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    work();
    [CATransaction commit];
}

// Puts the present look of a part of the window on top of it. Returns its number, or 0.
static int do_veil(Place *place, double x, double y, double wide, double tall) {
    static int number;
    NSWindow *window = window_of(place);
    if (!window) return 0;
    NSView *view = window.contentView;
    double fine = window.backingScaleFactor;
    CGImageRef image = look(view, x, y, wide, tall, fine);
    if (!image) return 0;
    Veil *veil = [Veil new];
    veil.wide = wide;
    veil.tall = tall;
    veil.fine = fine;
    quietly(^{
        veil.holder = [CALayer layer];
        veil.holder.geometryFlipped = YES;
        veil.holder.masksToBounds = YES;
        veil.holder.anchorPoint = CGPointZero;
        veil.holder.frame = CGRectMake(x, view.bounds.size.height - y - tall, wide, tall);
        veil.holder.autoresizingMask = kCALayerMinYMargin;  // Stays at the top when the window grows.
        veil.holder.zPosition = 10;
        veil.page = [CALayer layer];
        veil.page.contentsScale = fine;
        veil.page.contents = (__bridge id)image;
        veil.page.contentsGravity = kCAGravityResize;
        veil.page.magnificationFilter = kCAFilterNearest;
        veil.page.opaque = YES;
        veil.page.frame = CGRectMake(0, 0, wide, tall);
        [veil.holder addSublayer:veil.page];
        [view.layer addSublayer:veil.holder];
    });
    CGImageRelease(image);
    if (!veils) veils = [NSMutableDictionary dictionary];
    veils[@(++number)] = veil;
    return number;
}

// One picture of the wave, in dots of the screen. The old page keeps the side of the wave it still covers, moved by `shift`.
// `edge` is the place of the wave in every `step`-th line. The light is a strip of `wide` dots that starts at `left`.
static int do_wave(int number, const void *light, int wide, int tall, int left, double shift, const double *edge, int count, int step, int forward) {
    Veil *veil = veils[@(number)];
    if (!veil) return 0;
    double fine = veil.fine;
    size_t size = (size_t)wide * tall * 4;
    uint8_t *dots = malloc(size);
    if (!dots) return 0;
    memcpy(dots, light, size);
    CGImageRef glow = image_from(dots, wide, tall, false);
    CGMutablePathRef path = CGPathCreateMutable();
    double side = forward ? -8 : veil.wide + 8;  // The page is moved, so the shape moves against it.
    double back = shift / fine;
    CGPathMoveToPoint(path, NULL, side - back, -1);
    CGPathAddLineToPoint(path, NULL, edge[0] / fine - back, -1);
    for (int index = 0; index < count; index++) CGPathAddLineToPoint(path, NULL, edge[index] / fine - back, index * step / fine);
    CGPathAddLineToPoint(path, NULL, edge[count - 1] / fine - back, veil.tall + 1);
    CGPathAddLineToPoint(path, NULL, side - back, veil.tall + 1);
    CGPathCloseSubpath(path);
    quietly(^{
        if (!veil.shape) {
            veil.shape = [CAShapeLayer layer];
            veil.shape.frame = veil.page.bounds;
            veil.shape.contentsScale = fine;
            veil.shape.fillColor = CGColorGetConstantColor(kCGColorBlack);
            veil.page.mask = veil.shape;
            veil.light = [CALayer layer];
            veil.light.contentsScale = fine;
            veil.light.contentsGravity = kCAGravityResize;
            veil.light.magnificationFilter = kCAFilterNearest;
            [veil.holder addSublayer:veil.light];
        }
        veil.shape.path = path;
        veil.page.frame = CGRectMake(back, 0, veil.page.bounds.size.width, veil.page.bounds.size.height);
        veil.light.contents = (__bridge id)glow;
        veil.light.frame = CGRectMake(left / fine, 0, wide / fine, tall / fine);
    });
    CGPathRelease(path);
    CGImageRelease(glow);
    return 1;
}

static void do_veil_alpha(int number, double alpha) {
    Veil *veil = veils[@(number)];
    quietly(^{ veil.holder.opacity = alpha; });
}

// Shows only this much of the old page, from its upper left corner.
static void do_veil_size(int number, double wide, double tall) {
    Veil *veil = veils[@(number)];
    quietly(^{
        CGRect frame = veil.holder.frame;
        frame.origin.y += frame.size.height - tall;
        frame.size = CGSizeMake(wide, tall);
        veil.holder.frame = frame;
    });
}

static void do_veil_end(int number) {
    Veil *veil = veils[@(number)];
    if (!veil) return;
    quietly(^{ [veil.holder removeFromSuperlayer]; });
    [veils removeObjectForKey:@(number)];
}

#pragma mark Through Tk

// voxtide <what> <numbers>. Places and dots arrive as addresses.
static int command(void *data, void *interp, int count, const char *words[]) {
    const char *what = count > 1 ? words[1] : "";
    double number[16] = {0}, result = 0;
    void *address[16] = {0};
    for (int index = 2; index < count && index < 18; index++) {
        number[index - 2] = strtod(words[index], NULL);
        address[index - 2] = (void *)strtoull(words[index], NULL, 10);
    }
    const double *n = number;
#define IS(name, wanted) (!strcmp(what, name) && count == wanted + 2)
    if (IS("picture", 6)) result = do_picture(words[2], address[1], n[2], n[3], n[4], n[5]);
    else if (IS("patch", 6)) result = do_patch(words[2], address[1], n[2], n[3], n[4], n[5]);
    else if (IS("accept", 1)) result = do_accept(address[0]);
    else if (IS("dress", 4)) result = do_dress(address[0], n[1], n[2], n[3]);
    else if (IS("window", 2)) do_window(address[0], n[1]);
    else if (IS("front", 0)) do_front();
    else if (IS("look", 8)) result = do_look(address[0], n[1], n[2], n[3], n[4], n[5], address[6], n[7]);
    else if (IS("veil", 5)) result = do_veil(address[0], n[1], n[2], n[3], n[4]);
    else if (IS("wave", 10)) result = do_wave(n[0], address[1], n[2], n[3], n[4], n[5], address[6], n[7], n[8], n[9]);
    else if (IS("alpha", 2)) do_veil_alpha(n[0], n[1]);
    else if (IS("size", 3)) do_veil_size(n[0], n[1], n[2]);
    else if (IS("end", 1)) do_veil_end(n[0]);
    else {
        tcl_answer(interp, "voxtide: unknown work", NULL);
        return 1;
    }
    char text[32];
    snprintf(text, sizeof text, "%d", (int)result);
    tcl_answer(interp, text, (void *)1);  // Tcl makes a copy.
    return 0;
}

// For every window's Tcl once. Tk has to be running.
API void vt_start(void *interp) {
    static bool known;
    if (!known) tk_add_type(&voxtide);
    known = true;
    tcl_command(interp, "voxtide", command, NULL, NULL);
}

#pragma mark This Mac

API int vt_font(const char *path) {
    return CTFontManagerRegisterFontsForURL((__bridge CFURLRef)[NSURL fileURLWithPath:@(path)], kCTFontManagerScopeProcess, NULL);
}

API int vt_calm(void) { return NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion; }

API const char *vt_language(void) { return say(@[NSLocale.preferredLanguages.firstObject ?: @"en"]); }

API const char *vt_day(double seconds, const char *language) {
    NSDateFormatter *form = [NSDateFormatter new];
    NSString *here = NSLocale.currentLocale.localeIdentifier, *wanted = @(language);
    form.locale = [here hasPrefix:wanted] ? NSLocale.currentLocale : [NSLocale localeWithLocaleIdentifier:wanted];
    form.dateStyle = NSDateFormatterLongStyle;
    form.timeStyle = NSDateFormatterNoStyle;
    return say(@[[form stringFromDate:[NSDate dateWithTimeIntervalSince1970:seconds]]]);
}

#pragma mark Measuring

static IMP draw_before;
static double drawn[4];  // Times, seconds, longest, dots per point times area.

static void draw_measured(NSView *self, SEL name, NSRect part) {
    CFTimeInterval begin = CACurrentMediaTime();
    ((void (*)(id, SEL, NSRect))draw_before)(self, name, part);
    double took = CACurrentMediaTime() - begin;
    drawn[0] += 1;
    drawn[1] += took;
    drawn[2] = MAX(drawn[2], took);
    drawn[3] += part.size.width * part.size.height;
}

// The part of the screen that neither the menu bar nor the Dock covers, counted from the top left corner like Tk does.
API int vt_room(double room[4]) {
    NSScreen *here = NSScreen.mainScreen, *first = NSScreen.screens.firstObject;
    if (!here || !first) return 0;
    NSRect free = here.visibleFrame;
    room[0] = NSMinX(free);
    room[1] = NSMaxY(first.frame) - NSMaxY(free);
    room[2] = NSWidth(free);
    room[3] = NSHeight(free);
    return 1;
}

// How often the window was drawn since the last call, how long that took, and how much of it. Only for tests.
API void vt_measure(Place *place, double out[4]) {
    NSWindow *window = window_of(place);
    if (!draw_before && window) {
        Method method = class_getInstanceMethod(window.contentView.class, @selector(drawRect:));
        draw_before = method_setImplementation(method, (IMP)draw_measured);
    }
    memcpy(out, drawn, sizeof drawn);
    memset(drawn, 0, sizeof drawn);
}
