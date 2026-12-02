namespace CookieSync;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        // One instance only: two processes cannot share the same browser profile.
        using var mutex = new Mutex(true, @"Local\1688CookieSync.SingleInstance", out var first);
        if (!first)
        {
            MessageBox.Show("1688 账号同步已经在运行，请切换到已打开的窗口。", "1688 账号同步",
                MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        ApplicationConfiguration.Initialize();
        Application.Run(new MainForm());
    }
}
