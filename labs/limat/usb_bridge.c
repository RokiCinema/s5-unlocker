/*
 * Native macOS IOKit USB Service Mode transport for AREA 14 (VID 0x04DA, PID 0x2370).
 * Compiles into libusb_bridge.dylib with zero third-party dependencies.
 */

#include <CoreFoundation/CoreFoundation.h>
#include <IOKit/IOCFPlugIn.h>
#include <IOKit/IOKitLib.h>
#include <IOKit/usb/IOUSBLib.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define A14_PANASONIC_VID 0x04DA
#define A14_SERVICE_PID   0x2370
#define A14_TIMEOUT_MS    4000

typedef struct {
    io_service_t iface_service;
    IOCFPlugInInterface **iface_plug;
    IOUSBInterfaceInterface300 **usb;
    UInt8 out_pipe;
    UInt8 in_pipe;
} a14_usb_handle_t;

static void set_err(char *err, size_t err_len, const char *msg) {
    if (!err || err_len == 0) return;
    snprintf(err, err_len, "%s", msg ? msg : "USB error");
}

static void set_err_ior(char *err, size_t err_len, const char *prefix, IOReturn r) {
    if (!err || err_len == 0) return;
    if (r == kIOUSBTransactionTimeout) {
        snprintf(err, err_len, "USB timeout");
    } else if (r == kIOReturnExclusiveAccess) {
        snprintf(err, err_len, "Camera USB interface is busy in another app (close Chrome or other USB tools)");
    } else if (r == kIOReturnNoDevice || r == kIOReturnNotResponding) {
        snprintf(err, err_len, "Camera disconnected");
    } else {
        snprintf(err, err_len, "%s (0x%08X)", prefix, (unsigned)r);
    }
}

static int prepare_ctrl(IOUSBInterfaceInterface300 **usb, UInt16 index, char *err, size_t err_len) {
    IOUSBDevRequestTO req;
    memset(&req, 0, sizeof req);
    req.bmRequestType = 0x40;
    req.bRequest = 0;
    req.wValue = 0;
    req.wIndex = index;
    req.wLength = 0;
    req.noDataTimeout = A14_TIMEOUT_MS;
    req.completionTimeout = A14_TIMEOUT_MS;
    IOReturn r = (*usb)->ControlRequestTO(usb, 0, &req);
    if (r != kIOReturnSuccess) {
        set_err_ior(err, err_len, "USB control transfer failed", r);
        return -1;
    }
    return 0;
}

void a14_usb_close(void *raw) {
    a14_usb_handle_t *h = (a14_usb_handle_t *)raw;
    if (!h) return;
    if (h->usb) {
        (*h->usb)->USBInterfaceClose(h->usb);
        (*h->usb)->Release(h->usb);
        h->usb = NULL;
    }
    if (h->iface_plug) {
        IODestroyPlugInInterface(h->iface_plug);
        h->iface_plug = NULL;
    }
    if (h->iface_service) {
        IOObjectRelease(h->iface_service);
        h->iface_service = 0;
    }
    free(h);
}

void *a14_usb_open(char *err, size_t err_len) {
    CFMutableDictionaryRef match = IOServiceMatching(kIOUSBDeviceClassName);
    if (!match) {
        set_err(err, err_len, "Unable to create USB matching dictionary");
        return NULL;
    }
    int vid = A14_PANASONIC_VID;
    int pid = A14_SERVICE_PID;
    CFNumberRef vid_ref = CFNumberCreate(kCFAllocatorDefault, kCFNumberIntType, &vid);
    CFNumberRef pid_ref = CFNumberCreate(kCFAllocatorDefault, kCFNumberIntType, &pid);
    CFDictionarySetValue(match, CFSTR(kUSBVendorID), vid_ref);
    CFDictionarySetValue(match, CFSTR(kUSBProductID), pid_ref);
    CFRelease(vid_ref);
    CFRelease(pid_ref);

    io_iterator_t iter = 0;
    kern_return_t kr = IOServiceGetMatchingServices(kIOMainPortDefault, match, &iter);
    if (kr != KERN_SUCCESS) {
        set_err(err, err_len, "USB enumeration failed");
        return NULL;
    }

    io_service_t device = IOIteratorNext(iter);
    io_service_t second = device ? IOIteratorNext(iter) : 0;
    Boolean valid = IOIteratorIsValid(iter);
    IOObjectRelease(iter);
    if (second || !valid) {
        if (device) IOObjectRelease(device);
        if (second) IOObjectRelease(second);
        set_err(err, err_len, second ? "Connect only one Lumix in Service Mode, then try again."
                                     : "USB devices changed. Reconnect the camera.");
        return NULL;
    }
    if (!device) {
        set_err(err, err_len, "No Lumix DC-S5 found in USB Service Mode (hold Playback + AF-ON while powering on)");
        return NULL;
    }

    IOCFPlugInInterface **dev_plug = NULL;
    SInt32 score = 0;
    IOReturn r = IOCreatePlugInInterfaceForService(
        device, kIOUSBDeviceUserClientTypeID, kIOCFPlugInInterfaceID, &dev_plug, &score);
    IOObjectRelease(device);
    if (r != kIOReturnSuccess || !dev_plug) {
        set_err_ior(err, err_len, "Could not open camera USB device plugin", r);
        return NULL;
    }

    IOUSBDeviceInterface300 **dev = NULL;
    HRESULT hr = (*dev_plug)->QueryInterface(
        dev_plug, CFUUIDGetUUIDBytes(kIOUSBDeviceInterfaceID300), (LPVOID *)&dev);
    if (hr != S_OK || !dev) {
        IODestroyPlugInInterface(dev_plug);
        set_err(err, err_len, "Could not query camera USB device interface");
        return NULL;
    }

    UInt8 cur_cfg = 0;
    if ((*dev)->GetConfiguration(dev, &cur_cfg) == kIOReturnSuccess && cur_cfg == 0) {
        if ((*dev)->USBDeviceOpen(dev) == kIOReturnSuccess) {
            IOUSBConfigurationDescriptorPtr cfg_desc = NULL;
            if ((*dev)->GetConfigurationDescriptorPtr(dev, 0, &cfg_desc) == kIOReturnSuccess && cfg_desc) {
                (*dev)->SetConfiguration(dev, cfg_desc->bConfigurationValue);
            }
            (*dev)->USBDeviceClose(dev);
        }
    }

    IOUSBFindInterfaceRequest req;
    req.bInterfaceClass = kIOUSBFindInterfaceDontCare;
    req.bInterfaceSubClass = kIOUSBFindInterfaceDontCare;
    req.bInterfaceProtocol = kIOUSBFindInterfaceDontCare;
    req.bAlternateSetting = kIOUSBFindInterfaceDontCare;

    io_iterator_t interfaces = 0;
    r = (*dev)->CreateInterfaceIterator(dev, &req, &interfaces);
    (*dev)->Release(dev);
    IODestroyPlugInInterface(dev_plug);
    if (r != kIOReturnSuccess) {
        set_err_ior(err, err_len, "Could not enumerate camera USB interfaces", r);
        return NULL;
    }

    a14_usb_handle_t *found = NULL;
    io_service_t iface_service = 0;
    IOReturn last_open_err = kIOReturnNotFound;

    while ((iface_service = IOIteratorNext(interfaces)) != 0) {
        IOCFPlugInInterface **iface_plug = NULL;
        if (IOCreatePlugInInterfaceForService(
                iface_service, kIOUSBInterfaceUserClientTypeID, kIOCFPlugInInterfaceID,
                &iface_plug, &score) != kIOReturnSuccess || !iface_plug) {
            IOObjectRelease(iface_service);
            continue;
        }

        IOUSBInterfaceInterface300 **usb = NULL;
        if ((*iface_plug)->QueryInterface(
                iface_plug, CFUUIDGetUUIDBytes(kIOUSBInterfaceInterfaceID300),
                (LPVOID *)&usb) != S_OK || !usb) {
            IODestroyPlugInInterface(iface_plug);
            IOObjectRelease(iface_service);
            continue;
        }

        IOReturn open_rc = (*usb)->USBInterfaceOpen(usb);
        if (open_rc != kIOReturnSuccess) {
            last_open_err = open_rc;
            (*usb)->Release(usb);
            IODestroyPlugInInterface(iface_plug);
            IOObjectRelease(iface_service);
            continue;
        }

        UInt8 ep_count = 0;
        (*usb)->GetNumEndpoints(usb, &ep_count);
        UInt8 out_pipe = 0, in_pipe = 0;
        for (UInt8 pipe = 1; pipe <= ep_count; ++pipe) {
            UInt8 dir = 0, num = 0, xfer = 0, interval = 0;
            UInt16 max_pkt = 0;
            if ((*usb)->GetPipeProperties(usb, pipe, &dir, &num, &xfer, &max_pkt, &interval) != kIOReturnSuccess) {
                continue;
            }
            if (xfer == kUSBBulk && dir == kUSBOut && !out_pipe) out_pipe = pipe;
            if (xfer == kUSBBulk && dir == kUSBIn && !in_pipe) in_pipe = pipe;
        }

        if (out_pipe && in_pipe) {
            found = (a14_usb_handle_t *)calloc(1, sizeof(a14_usb_handle_t));
            if (!found) {
                (*usb)->USBInterfaceClose(usb);
                (*usb)->Release(usb);
                IODestroyPlugInInterface(iface_plug);
                IOObjectRelease(iface_service);
                IOObjectRelease(interfaces);
                set_err(err, err_len, "Out of memory");
                return NULL;
            }
            found->iface_service = iface_service;
            found->iface_plug = iface_plug;
            found->usb = usb;
            found->out_pipe = out_pipe;
            found->in_pipe = in_pipe;
            break;
        }

        (*usb)->USBInterfaceClose(usb);
        (*usb)->Release(usb);
        IODestroyPlugInInterface(iface_plug);
        IOObjectRelease(iface_service);
    }

    IOObjectRelease(interfaces);

    if (!found) {
        if (last_open_err != kIOReturnNotFound) {
            set_err_ior(err, err_len, "Could not claim camera Service Mode interface", last_open_err);
        } else {
            set_err(err, err_len, "No compatible USB bulk interface found on camera");
        }
        return NULL;
    }

    return found;
}

int a14_usb_exchange(
    void *raw,
    const uint8_t tx[16],
    uint8_t *out_type,
    uint8_t rx[16],
    char *err,
    size_t err_len
) {
    a14_usb_handle_t *h = (a14_usb_handle_t *)raw;
    if (!h || !h->usb || !tx || !out_type || !rx) {
        set_err(err, err_len, "Camera is not connected");
        return -1;
    }

    if (prepare_ctrl(h->usb, 0, err, err_len) != 0) return -1;

    uint8_t tx_buf[16];
    memcpy(tx_buf, tx, 16);
    IOReturn r = (*h->usb)->WritePipeTO(h->usb, h->out_pipe, tx_buf, 16, A14_TIMEOUT_MS, A14_TIMEOUT_MS);
    if (r != kIOReturnSuccess) {
        if (r == kIOUSBPipeStalled) (*h->usb)->ClearPipeStallBothEnds(h->usb, h->out_pipe);
        set_err_ior(err, err_len, "USB bulk write failed", r);
        return -1;
    }

    if (prepare_ctrl(h->usb, 1, err, err_len) != 0) return -1;

    uint8_t t = 0;
    UInt32 t_len = 1;
    r = (*h->usb)->ReadPipeTO(h->usb, h->in_pipe, &t, &t_len, A14_TIMEOUT_MS, A14_TIMEOUT_MS);
    if (r != kIOReturnSuccess || t_len != 1) {
        if (r == kIOUSBPipeStalled) (*h->usb)->ClearPipeStallBothEnds(h->usb, h->in_pipe);
        if (r != kIOReturnSuccess) set_err_ior(err, err_len, "USB reply type read failed", r);
        else set_err(err, err_len, "Short USB reply type read");
        return -1;
    }
    *out_type = t;

    if (prepare_ctrl(h->usb, 1, err, err_len) != 0) return -1;

    memset(rx, 0, 16);
    UInt32 rx_len = 16;
    r = (*h->usb)->ReadPipeTO(h->usb, h->in_pipe, rx, &rx_len, A14_TIMEOUT_MS, A14_TIMEOUT_MS);
    if (r != kIOReturnSuccess || rx_len != 16) {
        if (r == kIOUSBPipeStalled) (*h->usb)->ClearPipeStallBothEnds(h->usb, h->in_pipe);
        if (r != kIOReturnSuccess) set_err_ior(err, err_len, "USB reply frame read failed", r);
        else set_err(err, err_len, "Short USB reply frame read");
        return -1;
    }

    return 0;
}
