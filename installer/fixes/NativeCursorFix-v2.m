#import <Cocoa/Cocoa.h>
#import <objc/runtime.h>
#import <objc/message.h>
static char regionKey;
static BOOL inside_client(NSView *view) {
    NSWindow *window=view.window;
    if(!window||!window.keyWindow||!NSApp.active)return NO;
    return NSPointInRect([view convertPoint:window.mouseLocationOutsideOfEventStream fromView:nil],view.bounds);
}
static void sync_cursor(NSView *view,const char *reason) {
    if(!inside_client(view))return;
    Class cls=NSClassFromString(@"WineApplicationController");
    SEL shared=sel_registerName("sharedController"),update=sel_registerName("updateCursor:");
    if(!cls||![cls respondsToSelector:shared])return;
    id ctrl=((id(*)(id,SEL))objc_msgSend)(cls,shared);
    Ivar current=class_getInstanceVariable(cls,"cursorIsCurrent");
    Ivar wanted=class_getInstanceVariable(cls,"clientWantsCursorHidden");
    Ivar hidden=class_getInstanceVariable(cls,"cursorHidden");
    if(!ctrl||!current||!wanted||!hidden||![ctrl respondsToSelector:update])return;
    BOOL wants=*(BOOL*)((char*)(void*)ctrl+ivar_getOffset(wanted));
    BOOL before=*(BOOL*)((char*)(void*)ctrl+ivar_getOffset(hidden));
    /* AppKit may have replaced the cursor while Wine's cached flag stays true.
       Delegate both cursor selection and hide-count ownership back to Wine. */
    *(BOOL*)((char*)(void*)ctrl+ivar_getOffset(current))=NO;
    ((void(*)(id,SEL,BOOL))objc_msgSend)(ctrl,update,YES);
    static unsigned count;
    if(++count<=64)fprintf(stderr,"[WC3 NativeCursorFix v2] sync #%u reason=%s wantsHidden=%d hiddenBefore=%d hiddenAfter=%d\n",count,reason,wants,before,*(BOOL*)((char*)(void*)ctrl+ivar_getOffset(hidden)));
}
static void client_cursor_update(id view,SEL cmd,NSEvent *event){(void)cmd;(void)event;sync_cursor(view,"cursorUpdate");}
static void client_entered(id view,SEL cmd,NSEvent *event){(void)cmd;(void)event;sync_cursor(view,"mouseEntered");}
static void consumed_button(id view,SEL cmd,NSEvent *event) {
    (void)event;
    sync_cursor(view,sel_getName(cmd));
    const char *name=sel_getName(cmd);
    if(strstr(name,"Up:")){
        NSView *client=view;
        dispatch_async(dispatch_get_main_queue(),^{sync_cursor(client,"button-up deferred");});
    }
}
static void configure_window(NSWindow *window){
    Class wine=NSClassFromString(@"WineWindow");
    if(!window||!wine||![window isKindOfClass:wine])return;
    NSView *view=window.contentView;
    if(!view||objc_getAssociatedObject(view,&regionKey))return;
    Class c=object_getClass(view);
    if(!class_addMethod(c,@selector(cursorUpdate:),(IMP)client_cursor_update,"v@:@")){
        Method m=class_getInstanceMethod(c,@selector(cursorUpdate:));
        if(!m||method_getImplementation(m)!=(IMP)client_cursor_update){fprintf(stderr,"[WC3 NativeCursorFix v2] existing cursorUpdate preserved\n");return;}
    }
    class_addMethod(c,@selector(mouseEntered:),(IMP)client_entered,"v@:@");
    const char *buttons[]={"mouseDown:","mouseUp:","rightMouseDown:","rightMouseUp:","otherMouseDown:","otherMouseUp:"};
    for(unsigned i=0;i<sizeof(buttons)/sizeof(buttons[0]);i++)class_addMethod(c,sel_registerName(buttons[i]),(IMP)consumed_button,"v@:@");
    NSTrackingArea *area=[[NSTrackingArea alloc]initWithRect:NSZeroRect options:NSTrackingCursorUpdate|NSTrackingMouseEnteredAndExited|NSTrackingActiveInKeyWindow|NSTrackingInVisibleRect owner:view userInfo:nil];
    [view addTrackingArea:area];[area release];
    objc_setAssociatedObject(view,&regionKey,@YES,OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    [window enableCursorRects];[window invalidateCursorRectsForView:view];
    fprintf(stderr,"[WC3 NativeCursorFix v2] configured window=%s view=%s\n",object_getClassName(window),object_getClassName(view));
}
static void refresh_clients(const char *reason){for(NSWindow *window in NSApp.windows){configure_window(window);if(window.keyWindow)sync_cursor(window.contentView,reason);}}
__attribute__((constructor)) static void setup_native_cursor(void){
    fprintf(stderr,"[WC3 NativeCursorFix v2] loaded; event-driven Wine cursor-state synchronization\n");
    NSNotificationCenter *nc=NSNotificationCenter.defaultCenter;
    [nc addObserverForName:NSWindowDidBecomeKeyNotification object:nil queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note){configure_window(note.object);sync_cursor([note.object contentView],"became-key");}];
    [nc addObserverForName:NSApplicationDidBecomeActiveNotification object:nil queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note){(void)note;refresh_clients("application-active");}];
    /* Observe only F10/Escape release; do not consume or rewrite game input. */
    [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskKeyUp handler:^NSEvent*(NSEvent *event){
        if(event.keyCode==109||event.keyCode==53)dispatch_async(dispatch_get_main_queue(),^{refresh_clients("F10-or-Escape release");});
        return event;
    }];
    dispatch_async(dispatch_get_main_queue(),^{refresh_clients("initial");});
}
