# 小鱼窗口体检工具：列出 fish.py 进程的所有窗口状态
if (-not ("W6" -as [type])) {
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class W6 {
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int i);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
  public static string Find(uint target) {
    string outp = "";
    EnumWindows((h, l) => {
      uint pid; GetWindowThreadProcessId(h, out pid);
      if (pid == target) {
        RECT r; GetWindowRect(h, out r);
        int ex = GetWindowLong(h, -20);
        outp += string.Format("hwnd={0} vis={1} iconic={2} ex=0x{3:X} rect={4},{5},{6},{7}\n",
          h, IsWindowVisible(h), IsIconic(h), ex, r.L,r.T,r.R,r.B);
      }
      return true;
    }, IntPtr.Zero);
    return outp;
  }
}
'@
}
$t = (Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
  Where-Object { $_.CommandLine -like '*fish.py*' }).ProcessId
foreach ($x in $t) { [W6]::Find([uint32]$x) }
