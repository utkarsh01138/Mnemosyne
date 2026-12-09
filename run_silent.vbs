Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)

pythonw = "pythonw.exe"
If fso.FileExists(fso.BuildPath(scriptDir, "venv\Scripts\pythonw.exe")) Then
    pythonw = """" & fso.BuildPath(scriptDir, "venv\Scripts\pythonw.exe") & """"
ElseIf fso.FileExists(fso.BuildPath(scriptDir, ".venv\Scripts\pythonw.exe")) Then
    pythonw = """" & fso.BuildPath(scriptDir, ".venv\Scripts\pythonw.exe") & """"
End If

shell.CurrentDirectory = scriptDir
shell.Run pythonw & " run.py --desktop", 0, False
