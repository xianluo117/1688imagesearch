using System.Net.Http.Json;
using System.Reflection;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace CookieSync;

internal sealed class MainForm : Form
{
    private const string Server = "https://1688search.enjoyudaily.com";
    private const string LoginUrl = "https://login.1688.com/member/signin.htm";
    private const string IdentityUrl = "https://work.1688.com/home/page/index.htm?#app/accountmanagement/";
    private const string CheckUrl = "https://detail.1688.com/offer/844536936070.html";
    private const string RuntimeDownload = "https://go.microsoft.com/fwlink/p/?LinkId=2124703";

    private static readonly JsonSerializerOptions Json = new() { PropertyNameCaseInsensitive = true };
    private static readonly HttpClient Http = new(new HttpClientHandler { AllowAutoRedirect = false })
    {
        Timeout = TimeSpan.FromSeconds(30),
    };

    private readonly WebView2 browser = new() { Dock = DockStyle.Fill };
    private readonly Button syncButton = new() { Text = "同步到服务器", AutoSize = true, Padding = new Padding(10, 3, 10, 3) };
    private readonly Button loginButton = new() { Text = "登录 1688", AutoSize = true };
    private readonly Button switchButton = new() { Text = "切换账号", AutoSize = true };
    private readonly Label status = new() { AutoSize = true, Anchor = AnchorStyles.Left, Padding = new Padding(8, 0, 0, 0) };
    private readonly string? uploadKey = ReadUploadKey();
    private bool syncing;

    public MainForm()
    {
        Text = "1688 账号同步";
        Width = 1280;
        Height = 860;
        StartPosition = FormStartPosition.CenterScreen;
        Font = new Font("Microsoft YaHei UI", 9.5f);

        syncButton.Font = new Font(Font, FontStyle.Bold);
        syncButton.BackColor = Color.FromArgb(255, 115, 0);
        syncButton.ForeColor = Color.White;
        syncButton.FlatStyle = FlatStyle.Flat;
        syncButton.FlatAppearance.BorderSize = 0;

        var bar = new FlowLayoutPanel
        {
            Dock = DockStyle.Top, AutoSize = true, Padding = new Padding(8, 6, 8, 6),
            WrapContents = false, BackColor = Color.FromArgb(248, 249, 251),
        };
        bar.Controls.AddRange([syncButton, loginButton, switchButton, status]);
        Controls.Add(browser);
        Controls.Add(bar);

        syncButton.Click += async (_, _) => await SyncAsync();
        loginButton.Click += (_, _) => Navigate(LoginUrl);
        switchButton.Click += async (_, _) => await SwitchAccountAsync();
        Load += async (_, _) => await InitializeBrowserAsync();
        SetButtons(false);
        SetStatus("正在启动浏览器…", Color.DimGray);
    }

    private static string? ReadUploadKey()
    {
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("upload.key");
        if (stream is null) return null;
        using var reader = new StreamReader(stream);
        var key = reader.ReadToEnd().Trim();
        return key.Length > 0 ? key : null;
    }

    private async Task InitializeBrowserAsync()
    {
        try
        {
            // A dedicated profile keeps the 1688 login across restarts without touching the user's own browser.
            var dataDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "1688CookieSync", "browser");
            var environment = await CoreWebView2Environment.CreateAsync(null, dataDir);
            await browser.EnsureCoreWebView2Async(environment);
        }
        catch (WebView2RuntimeNotFoundException)
        {
            SetStatus("缺少 Microsoft Edge WebView2 运行库", Color.Firebrick);
            if (MessageBox.Show("这台电脑缺少 Microsoft Edge WebView2 运行库，需要先安装。\n\n点击“确定”打开下载页面，安装后重新打开本程序。",
                    Text, MessageBoxButtons.OKCancel, MessageBoxIcon.Warning) == DialogResult.OK)
            {
                System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(RuntimeDownload) { UseShellExecute = true });
            }
            return;
        }
        catch (Exception ex)
        {
            SetStatus("浏览器启动失败：" + ex.Message, Color.Firebrick);
            return;
        }

        var core = browser.CoreWebView2;
        core.Settings.AreDevToolsEnabled = false;
        core.Settings.IsStatusBarEnabled = false;
        // Keep pop-up logins inside the same window so their cookies land in this profile.
        core.NewWindowRequested += (_, e) => { e.Handled = true; core.Navigate(e.Uri); };
        SetButtons(true);
        if (uploadKey is null)
        {
            SetStatus("此版本未配置上传密钥，请联系管理员索取内部安装包。", Color.Firebrick);
            syncButton.Enabled = false;
        }
        else
        {
            SetStatus("请在下方登录 1688，登录后点击“同步到服务器”。", Color.DimGray);
        }
        Navigate(IdentityUrl);
    }

    private void Navigate(string url)
    {
        if (browser.CoreWebView2 is not null) browser.CoreWebView2.Navigate(url);
    }

    private async Task SwitchAccountAsync()
    {
        if (browser.CoreWebView2 is null || syncing) return;
        if (MessageBox.Show("将退出本程序里当前登录的 1688 账号，然后登录另一个账号。\n已同步到服务器的账号不受影响。\n\n继续吗？",
                Text, MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
        browser.CoreWebView2.CookieManager.DeleteAllCookies();
        await browser.CoreWebView2.Profile.ClearBrowsingDataAsync();
        SetStatus("已退出，请登录另一个 1688 账号，登录后点击“同步到服务器”。", Color.DimGray);
        Navigate(LoginUrl);
    }

    private async Task SyncAsync()
    {
        if (syncing || browser.CoreWebView2 is null || uploadKey is null) return;
        syncing = true;
        SetButtons(false);
        try
        {
            SetStatus("正在确认 1688 登录状态…", Color.DimGray);
            var identity = await OpenAndInspectAsync(IdentityUrl, s => s.LoggedIn);
            if (identity?.Risk == true)
            {
                await ReportRiskAsync(identity.Nickname);
                throw new SyncException("页面出现安全验证，请在下方完成验证后，再点一次“同步到服务器”。");
            }
            if (identity is null || identity.LoginRequired || !identity.LoggedIn)
            {
                throw new SyncException("还没登录 1688，或登录已失效。请在下方登录后再点一次“同步到服务器”。");
            }
            if (string.IsNullOrWhiteSpace(identity.Nickname))
            {
                throw new SyncException("没能识别出账号昵称，未上传。请确认页面显示的是已登录的账号。");
            }
            var nickname = identity.Nickname;

            SetStatus($"已识别账号“{nickname}”，正在检查商品页…", Color.DimGray);
            var check = await OpenAndInspectAsync(CheckUrl, s => s.Ready);
            if (check?.Risk == true)
            {
                await ReportRiskAsync(nickname);
                throw new SyncException("商品页出现安全验证，请在下方完成验证后，再点一次“同步到服务器”。");
            }
            if (check is null || check.LoginRequired || !check.Ready)
            {
                throw new SyncException("商品页未正常打开或要求重新登录，未上传。请稍后再试。");
            }

            var cookies = await CollectCookiesAsync();
            var userAgent = JsonSerializer.Deserialize<string>(
                await browser.CoreWebView2.ExecuteScriptAsync("navigator.userAgent")) ?? "";

            // Confirm the same account is still signed in right before uploading.
            var verify = await OpenAndInspectAsync(IdentityUrl, s => s.LoggedIn);
            if (verify is null || verify.Risk || !verify.LoggedIn || verify.Nickname != nickname)
            {
                throw new SyncException("同步过程中登录状态发生变化，未上传。请再点一次“同步到服务器”。");
            }

            SetStatus($"正在上传账号“{nickname}”…", Color.DimGray);
            var body = new
            {
                account_id = nickname,
                display_name = nickname,
                identity_source = verify.IdentitySource ?? identity.IdentitySource,
                login_confirmed = true,
                cookie_payload = new { exportedAt = DateTime.UtcNow.ToString("o"), cookies },
                user_agent = userAgent,
            };
            var result = await PostAsync("/api/v1/accounts/sync", body);
            if (result.GetProperty("status").GetString() != "updated"
                || result.GetProperty("account_id").GetString() != nickname)
            {
                throw new SyncException("服务器没有确认同步成功，请联系管理员。");
            }
            SetStatus($"同步成功：{nickname}（{DateTime.Now:HH:mm:ss}）", Color.ForestGreen);
        }
        catch (SyncException ex)
        {
            SetStatus(ex.Message, Color.Firebrick);
        }
        catch (TaskCanceledException)
        {
            SetStatus("连接服务器超时，请检查网络后重试。", Color.Firebrick);
        }
        catch (HttpRequestException)
        {
            SetStatus("无法连接服务器，请检查网络后重试。", Color.Firebrick);
        }
        catch (Exception ex)
        {
            SetStatus("同步失败：" + ex.Message, Color.Firebrick);
        }
        finally
        {
            syncing = false;
            SetButtons(true);
        }
    }

    /// <summary>Opens a page and polls it, like the extension, until it settles or 15 seconds pass.</summary>
    private async Task<PageState?> OpenAndInspectAsync(string url, Func<PageState, bool> done)
    {
        var core = browser.CoreWebView2;
        var sameBase = Uri.TryCreate(core.Source, UriKind.Absolute, out var current)
            && Uri.TryCreate(url, UriKind.Absolute, out var target)
            && Uri.Compare(current, target, UriComponents.HttpRequestUrl, UriFormat.Unescaped, StringComparison.OrdinalIgnoreCase) == 0;
        if (sameBase)
        {
            var quick = await TryInspectAsync(core);
            if (quick is not null && (quick.Risk || quick.LoginRequired || (quick.Ready && done(quick))))
            {
                return quick;
            }
        }

        var loaded = new TaskCompletionSource();
        void OnCompleted(object? s, CoreWebView2NavigationCompletedEventArgs e) => loaded.TrySetResult();
        core.NavigationCompleted += OnCompleted;
        try
        {
            if (sameBase) core.Reload(); else core.Navigate(url);
            await Task.WhenAny(loaded.Task, Task.Delay(TimeSpan.FromSeconds(20)));
        }
        finally
        {
            core.NavigationCompleted -= OnCompleted;
        }

        PageState? state = null;
        for (var i = 0; i < 30; i++)
        {
            state = await TryInspectAsync(core);
            if (state is not null && (state.Risk || state.LoginRequired || (state.Ready && done(state)))) break;
            await Task.Delay(500);
        }
        return state;
    }

    private static async Task<PageState?> TryInspectAsync(CoreWebView2 core)
    {
        try
        {
            var raw = await core.ExecuteScriptAsync(PageScripts.Inspect);
            return JsonSerializer.Deserialize<PageState>(raw, Json);
        }
        catch (Exception)
        {
            return null;
        }
    }

    private async Task<List<object>> CollectCookiesAsync()
    {
        // An empty URI returns every cookie in this profile, including HttpOnly ones such as cookie1/cookie2.
        var all = await browser.CoreWebView2.CookieManager.GetCookiesAsync("");
        var list = new List<object>();
        foreach (var c in all)
        {
            var domain = c.Domain.TrimStart('.');
            if (domain != "1688.com" && !domain.EndsWith(".1688.com", StringComparison.OrdinalIgnoreCase)) continue;
            double? expirationDate = null;
            if (!c.IsSession && c.Expires > DateTime.UnixEpoch)
            {
                var utc = c.Expires.Kind == DateTimeKind.Utc ? c.Expires : c.Expires.ToUniversalTime();
                expirationDate = new DateTimeOffset(utc, TimeSpan.Zero).ToUnixTimeSeconds();
            }
            list.Add(new
            {
                name = c.Name,
                value = c.Value,
                domain = c.Domain,
                path = c.Path,
                secure = c.IsSecure,
                httpOnly = c.IsHttpOnly,
                sameSite = c.SameSite switch
                {
                    CoreWebView2CookieSameSiteKind.Lax => "lax",
                    CoreWebView2CookieSameSiteKind.Strict => "strict",
                    _ => "no_restriction",
                },
                session = c.IsSession,
                expirationDate,
            });
        }
        if (list.Count == 0) throw new SyncException("没有读到 1688 的 Cookie，请确认已登录。");
        return list;
    }

    private async Task<JsonElement> PostAsync(string path, object body)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, Server + path)
        {
            Content = JsonContent.Create(body, options: new JsonSerializerOptions { DefaultIgnoreCondition = JsonIgnoreCondition.Never }),
        };
        request.Headers.Add("X-API-Key", uploadKey);
        using var response = await Http.SendAsync(request);
        if (!response.IsSuccessStatusCode)
        {
            throw new SyncException((int)response.StatusCode switch
            {
                401 => "服务器没有接受本程序的上传密钥，请联系管理员索取新版。",
                400 or 422 => "服务器拒绝了这次上传，请确认 1688 已登录后重试。",
                _ => $"服务器返回错误（HTTP {(int)response.StatusCode}），同步失败，请稍后重试。",
            });
        }
        return await response.Content.ReadFromJsonAsync<JsonElement>();
    }

    private async Task ReportRiskAsync(string? nickname)
    {
        if (string.IsNullOrWhiteSpace(nickname)) return;
        try { await PostAsync("/api/v1/accounts/risk", new { account_id = nickname }); }
        catch (Exception) { /* The user-facing message already explains the verification step. */ }
    }

    private void SetButtons(bool enabled)
    {
        syncButton.Enabled = enabled && uploadKey is not null;
        loginButton.Enabled = enabled;
        switchButton.Enabled = enabled;
        syncButton.Text = syncing ? "同步中…" : "同步到服务器";
    }

    private void SetStatus(string text, Color color)
    {
        status.Text = text;
        status.ForeColor = color;
    }

    private sealed class SyncException(string message) : Exception(message);
}
