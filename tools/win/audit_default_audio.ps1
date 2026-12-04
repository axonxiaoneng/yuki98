# Probe/Set Windows default audio playback endpoint (ASCII only).
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File audit_default_audio.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File audit_default_audio.ps1 -Set "SWD\MMDEVAPI\{0.0.0.00000000}.{GUID}"
param([string]$Set = "")

$cs = @'
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
public class MMDeviceEnumeratorComObject { }

[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IMMDeviceEnumerator {
    int EnumAudioEndpoints(int dataFlow, int stateMask, out IntPtr devices);
    int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint);
}

[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IMMDevice {
    int Activate(ref Guid iid, int clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
    int OpenPropertyStore(int access, out IntPtr props);
    int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
    int GetState(out int state);
}

[Guid("f8679f50-850a-41cf-9c72-430f290290c8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IPolicyConfig {
    int GetMixFormat([MarshalAs(UnmanagedType.LPWStr)] string id, out IntPtr fmt);
    int GetDeviceFormat([MarshalAs(UnmanagedType.LPWStr)] string id, bool def, out IntPtr fmt);
    int ResetDeviceFormat([MarshalAs(UnmanagedType.LPWStr)] string id);
    int SetDeviceFormat([MarshalAs(UnmanagedType.LPWStr)] string id, IntPtr end, IntPtr mix);
    int GetProcessingPeriod([MarshalAs(UnmanagedType.LPWStr)] string id, bool def, out long a, out long b);
    int SetProcessingPeriod([MarshalAs(UnmanagedType.LPWStr)] string id, ref long p);
    int GetShareMode([MarshalAs(UnmanagedType.LPWStr)] string id, out IntPtr mode);
    int SetShareMode([MarshalAs(UnmanagedType.LPWStr)] string id, IntPtr mode);
    int GetPropertyValue([MarshalAs(UnmanagedType.LPWStr)] string id, IntPtr key, out IntPtr pv);
    int SetPropertyValue([MarshalAs(UnmanagedType.LPWStr)] string id, IntPtr key, IntPtr pv);
    int SetDefaultEndpoint([MarshalAs(UnmanagedType.LPWStr)] string id, int role);
    int SetEndpointVisibility([MarshalAs(UnmanagedType.LPWStr)] string id, bool visible);
}

[Guid("870af99c-171d-4f9e-af0d-e63df40c2bc9")]
public class CPolicyConfigClient { }

public static class AudioAudit {
    public static string DefaultId(int role) {
        var en = (IMMDeviceEnumerator)(new MMDeviceEnumeratorComObject());
        IMMDevice dev;
        int hr = en.GetDefaultAudioEndpoint(0, role, out dev);
        if (hr != 0) return "HRESULT 0x" + hr.ToString("X8");
        string id;
        dev.GetId(out id);
        return id;
    }
    public static int SetDefault(string id, int role) {
        var pc = (IPolicyConfig)(new CPolicyConfigClient());
        return pc.SetDefaultEndpoint(id, role);
    }
}
'@

Add-Type -TypeDefinition $cs -Language CSharp | Out-Null

$roles = @{ 0 = "Console"; 1 = "Multimedia"; 2 = "Communications" }
foreach ($r in @(0, 1, 2)) {
    $id = [AudioAudit]::DefaultId($r)
    Write-Output ("DEFAULT role={0} id={1}" -f $roles[$r], $id)
}

if ($Set -ne "") {
    foreach ($r in @(0, 1, 2)) {
        $hr = [AudioAudit]::SetDefault($Set, $r)
        Write-Output ("SET role={0} hr=0x{1}" -f $roles[$r], $hr.ToString("X8"))
    }
    foreach ($r in @(0, 1, 2)) {
        Write-Output ("AFTER role={0} id={1}" -f $roles[$r], [AudioAudit]::DefaultId($r))
    }
}
