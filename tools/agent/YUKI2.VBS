' Yuki command channel agent (HTTP via XMLHTTP)
Option Explicit
Dim fso, sh, base, http, post, cmd, out, ts, p
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = "http://10.0.2.2:8000"
If Not fso.FolderExists("C:\AGENT") Then fso.CreateFolder "C:\AGENT"

Sub NetPost(s)
  On Error Resume Next
  Dim q
  Set q = CreateObject("MSXML2.XMLHTTP")
  If Err.Number <> 0 Then
    Err.Clear
    Set q = CreateObject("Microsoft.XMLHTTP")
  End If
  q.Open "POST", base & "/agent/upload", False
  q.Send s
  Err.Clear
  On Error Goto 0
End Sub

Do
  On Error Resume Next
  Set http = CreateObject("MSXML2.XMLHTTP")
  If Err.Number <> 0 Then
    Err.Clear
    Set http = CreateObject("Microsoft.XMLHTTP")
  End If
  http.Open "GET", base & "/agent/next2.txt" & "?t=" & Int(Timer * 1000), False
  http.Send
  Dim st, bl
  st = 0
  bl = 0
  If Err.Number = 0 Then
    st = http.Status
    On Error Resume Next
    bl = UBound(http.responseBody) + 1
    If Err.Number <> 0 Then bl = -1
    Err.Clear
  End If
  ' read command body: responseText first (proven 37 bytes available), file fallback
  cmd = ""
  If st = 200 Then
    On Error Resume Next
    cmd = http.responseText
    If Err.Number <> 0 Then
      Err.Clear
      cmd = ""
    End If
    If Len(cmd) = 0 Then
      Dim sn
      Set sn = CreateObject("ADODB.Stream")
      If Err.Number = 0 Then
        sn.Type = 1
        sn.Open
        sn.Write http.responseBody
        sn.SaveToFile "C:\AGENT\next2.txt", 2
        sn.Close
      End If
      Err.Clear
      If fso.FileExists("C:\AGENT\next2.txt") Then cmd = fso.OpenTextFile("C:\AGENT\next2.txt", 1).ReadAll
      Err.Clear
    End If
  End If
  On Error Goto 0
  ' heartbeat AFTER reading so cmdlen is visible
  Dim ex
  ex = 0
  If fso.FileExists("C:\AGENT\next2.txt") Then ex = 1
  On Error Resume Next
  NetPost "HB status=" & st & " bodybytes=" & bl & " cmdlen=" & Len(cmd) & " file=" & ex
  Err.Clear
  On Error Goto 0
  If Len(cmd) > 3 Then
    On Error Resume Next
    NetPost "STEP1 fetched " & Len(cmd) & " bytes"
    p = "C:\AGENT\run.bat"
    Set ts = fso.CreateTextFile(p, True)
    ts.Write cmd
    ts.Close
    NetPost "STEP2 wrote run.bat"
    If fso.FileExists("C:\AGENT\out.txt") Then fso.DeleteFile "C:\AGENT\out.txt", True
    sh.Run "command.com /c C:\AGENT\run.bat", 1, True
    NetPost "STEP3 executed err=" & Err.Number
    out = "(no output)"
    If fso.FileExists("C:\AGENT\out.txt") Then out = fso.OpenTextFile("C:\AGENT\out.txt", 1).ReadAll
    NetPost "STEP4 read " & Len(out) & " bytes err=" & Err.Number
    NetPost cmd & vbCrLf & "----- OUTPUT -----" & vbCrLf & out
    Err.Clear
    On Error Goto 0
    ' delete local command file so it does not run twice
    On Error Resume Next
    If fso.FileExists("C:\AGENT\next2.txt") Then fso.DeleteFile "C:\AGENT\next2.txt", True
    Err.Clear
  End If
  Err.Clear
  On Error Goto 0
  ' Win98 WSH has no WScript.Sleep -> busy wait with Timer (1.5s)
  Dim t0
  t0 = Timer
  Do While Timer < t0 + 1.5
    If Timer < t0 Then Exit Do
  Loop
Loop
