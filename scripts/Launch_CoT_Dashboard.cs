using System;
using System.Diagnostics;
using System.IO;
using System.Threading;

internal static class LaunchCoTDashboard
{
    private static int Main()
    {
        string projectDirectory = @"C:\Users\vfernandes\Documents\Projects\cftc-cot-dashboard";
        string pythonExecutable = @"C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe";

        if (!Directory.Exists(projectDirectory))
        {
            MessageBox("Project folder not found:\n" + projectDirectory);
            return 1;
        }
        if (!File.Exists(pythonExecutable))
        {
            MessageBox("Python environment not found:\n" + pythonExecutable);
            return 1;
        }

        ProcessStartInfo startInfo = new ProcessStartInfo
        {
            FileName = pythonExecutable,
            Arguments = "-m streamlit run .\\CoT_streamlit.py --server.port 8502 --server.headless true --browser.gatherUsageStats false",
            WorkingDirectory = projectDirectory,
            UseShellExecute = false,
            CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden,
        };

        try
        {
            Process.Start(startInfo);
            Thread.Sleep(4000);

            ProcessStartInfo browser = new ProcessStartInfo
            {
                FileName = "http://localhost:8502",
                UseShellExecute = true,
            };
            Process.Start(browser);
            return 0;
        }
        catch (Exception exception)
        {
            MessageBox("Could not launch the dashboard:\n" + exception.Message);
            return 1;
        }
    }

    private static void MessageBox(string message)
    {
        string script = "$w=New-Object -ComObject WScript.Shell; $w.Popup(" +
            "'" + message.Replace("'", "''") + "',10,'CFTC CoT Dashboard','48')";
        ProcessStartInfo startInfo = new ProcessStartInfo
        {
            FileName = "powershell.exe",
            Arguments = "-NoProfile -ExecutionPolicy Bypass -Command \"" + script.Replace("\"", "\\\"") + "\"",
            UseShellExecute = false,
            CreateNoWindow = true,
        };
        Process.Start(startInfo);
    }
}
