using System;
using System.Diagnostics;
using System.IO;
using System.Threading;

class Program
{
    static void Main(string[] args)
    {
        Console.Title = "Data-Scope Launcher";
        Console.ForegroundColor = ConsoleColor.Magenta;
        Console.WriteLine("==================================================");
        Console.WriteLine("              DATA-SCOPE LAUNCHER                 ");
        Console.WriteLine("==================================================");
        Console.ResetColor();

        string baseDir = AppDomain.CurrentDomain.BaseDirectory;
        string venvStreamlit = Path.Combine(baseDir, ".venv", "Scripts", "streamlit.exe");
        string appPy = Path.Combine(baseDir, "app.py");

        if (!File.Exists(venvStreamlit))
        {
            Console.ForegroundColor = ConsoleColor.Red;
            Console.WriteLine("[ERROR] Could not find the Python environment at:");
            Console.WriteLine("  " + venvStreamlit);
            Console.WriteLine("\nPlease ensure the .venv folder is present in this directory.");
            Console.ResetColor();
            Console.WriteLine("\nPress any key to exit...");
            Console.ReadKey();
            return;
        }

        if (!File.Exists(appPy))
        {
            Console.ForegroundColor = ConsoleColor.Red;
            Console.WriteLine("[ERROR] Could not find app.py at:");
            Console.WriteLine("  " + appPy);
            Console.ResetColor();
            Console.WriteLine("\nPress any key to exit...");
            Console.ReadKey();
            return;
        }

        Console.ForegroundColor = ConsoleColor.Cyan;
        Console.WriteLine("\nStarting Data-Scope server...");
        Console.WriteLine("Local URL: http://localhost:8501");
        Console.WriteLine("\nOpening your default web browser in 2 seconds...");
        Console.WriteLine("--------------------------------------------------");
        Console.WriteLine("NOTE: Keep this window open while using the app.");
        Console.WriteLine("To stop the app, press Ctrl+C or close this window.");
        Console.WriteLine("--------------------------------------------------\n");
        Console.ResetColor();

        // Launch browser in a background thread after a short delay
        new Thread(() =>
        {
            Thread.Sleep(2500);
            try
            {
                Process.Start(new ProcessStartInfo
                {
                    FileName = "http://localhost:8501",
                    UseShellExecute = true
                });
            }
            catch { }
        }).Start();

        // Start streamlit using the .venv executable
        ProcessStartInfo psi = new ProcessStartInfo
        {
            FileName = venvStreamlit,
            Arguments = "run \"" + appPy + "\" --server.port 8501 --server.address 0.0.0.0 --server.headless false",
            WorkingDirectory = baseDir,
            UseShellExecute = false
        };

        try
        {
            using (Process proc = Process.Start(psi))
            {
                proc.WaitForExit();
            }
        }
        catch (Exception ex)
        {
            Console.ForegroundColor = ConsoleColor.Red;
            Console.WriteLine("Error launching Data-Scope: " + ex.Message);
            Console.ResetColor();
            Console.WriteLine("Press any key to exit...");
            Console.ReadKey();
        }
    }
}
