#include <windows.h>
#include <stdio.h>
#include <wchar.h>

static wchar_t exe[32768], cmd[32768];

int wmain(int argc, wchar_t **argv) {
    DWORD n = GetModuleFileNameW(NULL, exe, 32768);
    if (!n || n >= 32000) return 1;
    wchar_t *tail = wcsrchr(exe, L'\\');
    if (!tail) return 1;
    *tail = 0;
    if (!SetCurrentDirectoryW(exe)) return 1;
    wcscpy(tail, L"\\runtime\\python.exe");
    int test = argc == 2 && !wcscmp(argv[1], L"--no-open");
    swprintf(cmd, 32768, L"\"%ls\" -I -X utf8 -B -u \"Lectio app samlet.py\"%ls", exe,
             test ? L" --no-open" : L"");
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi = {0};
    si.cb = sizeof(si);
    if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        MessageBoxW(NULL, L"Pak hele ZIP-filen ud, og start Lectio igen.", L"Lectio", MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread);
    SetConsoleCtrlHandler(NULL, TRUE);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    if (code && !test) {
        puts("Lectio stoppede. Tryk Enter for at lukke.");
        getchar();
    }
    return (int)code;
}
