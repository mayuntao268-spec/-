package cn.huoke.app

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val Ink = Color(0xFF172B3A)
private val Gold = Color(0xFFC28B42)
private val Canvas = Color(0xFFF4F6F8)
private val Muted = Color(0xFF7B8792)
private val Green = Color(0xFF2D806B)

data class Lead(
    val id: String, val platform: String, val product: String, val direction: String,
    val level: String, val nickname: String, val content: String, val link: String,
    val status: String, val createdAt: Long
)

class MainActivity : ComponentActivity() {
    private val oauthEvent = mutableStateOf<String?>(null)

    private fun readOAuthIntent(intent: Intent?) {
        val uri = intent?.data ?: return
        if (uri.scheme == "huoke" && uri.host == "oauth") {
            val platform = uri.getQueryParameter("platform") ?: "平台"
            val status = uri.getQueryParameter("status") ?: "unknown"
            oauthEvent.value = if (status == "success") "$platform 授权凭证已保存，请检查登录状态" else "$platform 授权未完成"
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        readOAuthIntent(intent)
        setContent { HuokeApp(oauthEvent.value) { oauthEvent.value = null } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        readOAuthIntent(intent)
    }
}

private fun loadLeads(context: Context): List<Lead> = try {
    val raw = context.getSharedPreferences("huoke_local", Context.MODE_PRIVATE).getString("leads", "[]") ?: "[]"
    val array = JSONArray(raw)
    (0 until array.length()).map { i ->
        val o = array.getJSONObject(i)
        Lead(o.optString("id"), o.optString("platform"), o.optString("product"), o.optString("direction"),
            o.optString("level"), o.optString("nickname"), o.optString("content"), o.optString("link"),
            o.optString("status", "待跟进"), o.optLong("createdAt"))
    }
} catch (_: Exception) { emptyList() }

private fun saveLeads(context: Context, leads: List<Lead>) {
    val array = JSONArray()
    leads.forEach { l -> array.put(JSONObject().apply {
        put("id", l.id); put("platform", l.platform); put("product", l.product); put("direction", l.direction)
        put("level", l.level); put("nickname", l.nickname); put("content", l.content); put("link", l.link)
        put("status", l.status); put("createdAt", l.createdAt)
    }) }
    context.getSharedPreferences("huoke_local", Context.MODE_PRIVATE).edit().putString("leads", array.toString()).apply()
}


private suspend fun fetchServerLeads(baseUrl: String, apiKey: String): List<Lead> = withContext(Dispatchers.IO) {
    val connection = URL(baseUrl.trimEnd('/') + "/api/social-leads").openConnection() as HttpURLConnection
    try {
        connection.requestMethod = "GET"
        connection.connectTimeout = 12000
        connection.readTimeout = 20000
        connection.setRequestProperty("Authorization", "Bearer $apiKey")
        val code = connection.responseCode
        val stream = if (code in 200..299) connection.inputStream else connection.errorStream
        val body = stream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        if (code !in 200..299) throw IllegalStateException("接口返回 $code：" + body.take(180))
        val array = JSONArray(body)
        (0 until array.length()).mapNotNull { i ->
            val o = array.optJSONObject(i) ?: return@mapNotNull null
            val content = o.optString("content_text")
            if (content.isBlank()) return@mapNotNull null
            val terms = o.optJSONArray("product_terms")
            val termText = if (terms == null) "" else (0 until terms.length()).joinToString(" ") { terms.optString(it) }
            val product = if (termText.contains("白银") || termText.contains("银条") || content.contains("白银") || content.contains("银条")) "白银" else "黄金"
            val platform = if (o.optString("platform") == "kuaishou") "快手" else "抖音"
            val score = o.optInt("intent_score", 0)
            Lead("server-" + o.optString("id"), platform, product, "买入",
                if (score >= 95) "高意向" else "中意向", o.optString("author_nickname"),
                content, o.optString("post_url"), o.optString("status", "待跟进"), System.currentTimeMillis())
        }
    } finally { connection.disconnect() }
}


private suspend fun fetchPlatformStatus(baseUrl: String, apiKey: String): JSONObject = withContext(Dispatchers.IO) {
    val connection = URL(baseUrl.trimEnd('/') + "/api/status").openConnection() as HttpURLConnection
    try {
        connection.requestMethod = "GET"
        connection.connectTimeout = 12000
        connection.readTimeout = 20000
        connection.setRequestProperty("Authorization", "Bearer $apiKey")
        val code = connection.responseCode
        val stream = if (code in 200..299) connection.inputStream else connection.errorStream
        val body = stream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        if (code !in 200..299) throw IllegalStateException("接口返回 $code：" + body.take(180))
        JSONObject(body)
    } finally { connection.disconnect() }
}

private suspend fun runPlatformCollection(baseUrl: String, apiKey: String, platform: String, keywords: String): JSONObject = withContext(Dispatchers.IO) {
    val path = if (platform == "douyin") "/api/collect/douyin" else "/api/collect/kuaishou"
    val connection = URL(baseUrl.trimEnd('/') + path).openConnection() as HttpURLConnection
    try {
        connection.requestMethod = "POST"
        connection.doOutput = true
        connection.connectTimeout = 15000
        connection.readTimeout = 90000
        connection.setRequestProperty("Authorization", "Bearer $apiKey")
        connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
        val payload = if (platform == "douyin") JSONObject().put("keywords", JSONArray(keywords.split(",").map { it.trim() }.filter { it.isNotBlank() })) else JSONObject()
        connection.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
        val code = connection.responseCode
        val stream = if (code in 200..299) connection.inputStream else connection.errorStream
        val body = stream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        if (code !in 200..299) throw IllegalStateException("接口返回 $code：" + body.take(220))
        JSONObject(body)
    } finally { connection.disconnect() }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HuokeApp(oauthEvent: String? = null, onOAuthEventShown: () -> Unit = {}) {
    val context = LocalContext.current
    LaunchedEffect(oauthEvent) {
        if (!oauthEvent.isNullOrBlank()) {
            Toast.makeText(context, oauthEvent, Toast.LENGTH_LONG).show()
            onOAuthEventShown()
        }
    }
    val leads = remember { mutableStateListOf<Lead>().apply { addAll(loadLeads(context)) } }
    var tab by remember { mutableIntStateOf(0) }
    var showAdd by remember { mutableStateOf(false) }
    var selected by remember { mutableStateOf<Lead?>(null) }
    var query by remember { mutableStateOf("") }
    var directionFilter by remember { mutableStateOf("全部") }
    var productFilter by remember { mutableStateOf("全部") }
    var levelFilter by remember { mutableStateOf("全部") }
    var keywords by remember {
        mutableStateOf(context.getSharedPreferences("huoke_local", 0)
            .getString("keywords", "黄金求购,购买黄金,买金条,金条求购,黄金多少钱一克,白银求购,购买白银,买银条,银条求购,白银多少钱一克") ?: "")
    }
    MaterialTheme(colorScheme = lightColorScheme(primary = Ink, secondary = Gold, background = Canvas, surface = Color.White, onPrimary = Color.White, onSurface = Ink)) {
        Scaffold(
            containerColor = Canvas,
            topBar = {
                Row(Modifier.fillMaxWidth().background(Color.White).padding(horizontal = 20.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(38.dp).background(Ink, RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
                        Text("货", color = Gold, fontWeight = FontWeight.Bold, fontSize = 21.sp)
                    }
                    Spacer(Modifier.width(11.dp))
                    Column(Modifier.weight(1f)) {
                        Text("货客", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = Ink)
                        Text("黄金 · 白银意向客户管理", fontSize = 11.sp, color = Muted)
                    }
                    Surface(color = Color(0xFFFFF4E5), shape = CircleShape) {
                        Text("待连接平台", Modifier.padding(horizontal = 10.dp, vertical = 6.dp), color = Color(0xFF9A682A), fontSize = 11.sp)
                    }
                }
            },
            bottomBar = {
                NavigationBar(containerColor = Color.White) {
                    listOf("总览", "客户", "采集", "设置").forEachIndexed { index, label ->
                        NavigationBarItem(selected = tab == index, onClick = { tab = index },
                            icon = { Text(listOf("⌂", "▤", "⌕", "⚙")[index], fontSize = 19.sp) },
                            label = { Text(label, fontSize = 11.sp) })
                    }
                }
            },
            floatingActionButton = {
                if (tab == 1) FloatingActionButton(onClick = { showAdd = true }, containerColor = Ink, contentColor = Gold) {
                    Text("+", fontSize = 27.sp)
                }
            }
        ) { padding ->
            when (tab) {
                0 -> HomeScreen(leads, Modifier.padding(padding), { tab = 1 }, { showAdd = true })
                1 -> LeadsScreen(leads, query, { query = it }, directionFilter, { directionFilter = it },
                    productFilter, { productFilter = it }, levelFilter, { levelFilter = it }, Modifier.padding(padding)) { selected = it }
                2 -> CollectionScreen(keywords, { keywords = it; context.getSharedPreferences("huoke_local", 0).edit().putString("keywords", it).apply() }, Modifier.padding(padding)) { incoming ->
                    val known = leads.map { it.id }.toSet()
                    val fresh = incoming.filter { it.id !in known }
                    if (fresh.isNotEmpty()) {
                        leads.addAll(0, fresh)
                        saveLeads(context, leads)
                    }
                }
                else -> SettingsScreen(leads, Modifier.padding(padding))
            }
        }
    }
    if (showAdd) AddLeadDialog(onDismiss = { showAdd = false }) { lead ->
        val duplicate = leads.any { saved ->
            saved.platform == lead.platform &&
                ((lead.link.isNotBlank() && saved.link == lead.link) || saved.content.trim() == lead.content.trim())
        }
        if (duplicate) {
            Toast.makeText(context, "重复线索已跳过", Toast.LENGTH_SHORT).show()
        } else {
            leads.add(0, lead)
            saveLeads(context, leads)
        }
        showAdd = false
    }
    selected?.let { lead ->
        LeadDetailDialog(lead, { selected = null }) { status ->
            val index = leads.indexOfFirst { it.id == lead.id }
            if (index >= 0) { leads[index] = leads[index].copy(status = status); saveLeads(context, leads) }
            selected = null
        }
    }
}

@Composable
private fun PageTitle(title: String, subtitle: String) {
    Column(Modifier.padding(start = 18.dp, end = 18.dp, top = 18.dp, bottom = 12.dp)) {
        Text(title, fontSize = 23.sp, fontWeight = FontWeight.Bold, color = Ink)
        Spacer(Modifier.height(4.dp)); Text(subtitle, fontSize = 12.sp, color = Muted)
    }
}

@Composable
private fun HomeScreen(leads: List<Lead>, modifier: Modifier, onOpenLeads: () -> Unit, onAdd: () -> Unit) {
    val high = leads.count { it.level == "高意向" }
    val pending = leads.count { it.status == "待跟进" }
    Column(modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        PageTitle("客户总览", "只管理明确表达黄金、白银买卖需求的线索")
        Row(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
            MetricCard("客户总数", leads.size.toString(), "已保存线索", Modifier.weight(1f), Ink)
            MetricCard("高意向", high.toString(), "明确交易需求", Modifier.weight(1f), Green)
            MetricCard("待跟进", pending.toString(), "尚未联系", Modifier.weight(1f), Gold)
        }
        Spacer(Modifier.height(18.dp))
        Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp), colors = CardDefaults.cardColors(containerColor = Ink), shape = RoundedCornerShape(18.dp)) {
            Column(Modifier.padding(18.dp)) {
                Text("货客工作台", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                Spacer(Modifier.height(6.dp))
                Text("客户管理已就绪。连接货客服务并完成平台授权后，才能开始搜索和筛选真实客户。", color = Color(0xFFD5DDE3), fontSize = 12.sp)
                Spacer(Modifier.height(14.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = onOpenLeads, colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Ink)) { Text("查看客户") }
                    OutlinedButton(onClick = onAdd, colors = ButtonDefaults.outlinedButtonColors(contentColor = Color.White)) { Text("手动录入") }
                }
            }
        }
        PageTitle("客户方向", "按真实表达的交易方向分别管理")
        Row(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            DirectionCard("买入黄金 / 白银", leads.count { it.direction == "买入" }, Modifier.weight(1f))
            DirectionCard("卖出黄金 / 白银", leads.count { it.direction == "卖出" }, Modifier.weight(1f))
        }
        PageTitle("最近线索", "新保存的客户会显示在这里")
        if (leads.isEmpty()) EmptyState("暂无线索", "接入数据前，可以先手动录入客户资料。")
        else leads.take(3).forEach { LeadRow(it, Modifier.padding(horizontal = 16.dp, vertical = 4.dp)) {} }
        Spacer(Modifier.height(24.dp))
    }
}

@Composable
private fun MetricCard(title: String, value: String, hint: String, modifier: Modifier, accent: Color) {
    Card(modifier, colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(15.dp)) {
        Column(Modifier.padding(11.dp)) {
            Text(title, fontSize = 11.sp, color = Muted); Spacer(Modifier.height(8.dp))
            Text(value, fontSize = 25.sp, fontWeight = FontWeight.Bold, color = accent)
            Text(hint, fontSize = 9.sp, color = Muted, maxLines = 1)
        }
    }
}

@Composable
private fun DirectionCard(title: String, count: Int, modifier: Modifier) {
    Card(modifier, colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(15.dp)) {
        Column(Modifier.padding(15.dp)) {
            Text(title, fontSize = 12.sp, color = Muted); Spacer(Modifier.height(8.dp))
            Text(count.toString(), fontSize = 23.sp, color = Ink, fontWeight = FontWeight.Bold)
            Text("条线索", fontSize = 10.sp, color = Muted)
        }
    }
}

@Composable
private fun LeadsScreen(
    leads: List<Lead>, query: String, onQuery: (String) -> Unit,
    direction: String, onDirection: (String) -> Unit, product: String, onProduct: (String) -> Unit,
    level: String, onLevel: (String) -> Unit, modifier: Modifier, onSelect: (Lead) -> Unit
) {
    val filtered = leads.filter {
        (query.isBlank() || it.content.contains(query, true) || it.nickname.contains(query, true)) &&
        (direction == "全部" || it.direction == direction) &&
        (product == "全部" || it.product == product) && (level == "全部" || it.level == level)
    }
    Column(modifier.fillMaxSize()) {
        PageTitle("客户线索", "搜索、筛选并管理黄金和白银交易意向")
        OutlinedTextField(query, onQuery, Modifier.fillMaxWidth().padding(horizontal = 16.dp),
            placeholder = { Text("搜索昵称、评论内容") }, singleLine = true, shape = RoundedCornerShape(13.dp))
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 14.dp, vertical = 9.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf("全部", "买入", "卖出").forEach { FilterChip(direction == it, { onDirection(it) }, label = { Text(it) }) }
            listOf("全部", "黄金", "白银").forEach { FilterChip(product == it, { onProduct(it) }, label = { Text(it) }) }
            listOf("全部", "高意向", "中意向").forEach { FilterChip(level == it, { onLevel(it) }, label = { Text(it) }) }
        }
        Text("共 ${filtered.size} 条线索", Modifier.padding(horizontal = 18.dp, vertical = 3.dp), color = Muted, fontSize = 11.sp)
        if (filtered.isEmpty()) EmptyState("没有匹配的客户", if (leads.isEmpty()) "目前还没有真实客户数据。" else "试试调整搜索词或筛选条件。")
        else LazyColumn(contentPadding = PaddingValues(bottom = 90.dp)) {
            items(filtered, key = { it.id }) { lead -> LeadRow(lead, Modifier.padding(horizontal = 16.dp, vertical = 5.dp)) { onSelect(lead) } }
        }
    }
}

@Composable
private fun LeadRow(lead: Lead, modifier: Modifier = Modifier, onClick: () -> Unit) {
    Card(modifier.fillMaxWidth().clickable { onClick() }, colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(14.dp)) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(lead.nickname.ifBlank { "未填写昵称" }, Modifier.weight(1f), color = Ink, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                Surface(color = if (lead.level == "高意向") Color(0xFFE6F4EE) else Color(0xFFFFF2DF), shape = CircleShape) {
                    Text(lead.level, Modifier.padding(horizontal = 9.dp, vertical = 4.dp), color = if (lead.level == "高意向") Green else Color(0xFF9A682A), fontSize = 10.sp)
                }
            }
            Spacer(Modifier.height(7.dp)); Text("${lead.platform} · ${lead.product} · ${lead.direction}", color = Muted, fontSize = 11.sp)
            Spacer(Modifier.height(5.dp)); Text(lead.content, color = Ink, fontSize = 12.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Spacer(Modifier.height(8.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(lead.status, color = Gold, fontSize = 10.sp); Spacer(Modifier.weight(1f))
                Text(formatTime(lead.createdAt), color = Muted, fontSize = 10.sp)
            }
        }
    }
}

@Composable
private fun CollectionScreen(keywords: String, onKeywords: (String) -> Unit, modifier: Modifier, onServerLeads: (List<Lead>) -> Unit) {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("huoke_local", Context.MODE_PRIVATE) }
    var apiBaseUrl by remember { mutableStateOf(prefs.getString("api_base_url", "") ?: "") }
    var editing by remember { mutableStateOf(false) }
    var editingServer by remember { mutableStateOf(false) }
    var serverDraft by remember { mutableStateOf(apiBaseUrl) }
    var apiKey by remember { mutableStateOf(prefs.getString("api_key", "") ?: "") }
    var apiKeyDraft by remember { mutableStateOf(apiKey) }
    var busy by remember { mutableStateOf(false) }
    var syncMessage by remember { mutableStateOf("先检查账号登录状态") }
    var douyinStatus by remember { mutableStateOf("未检查") }
    var kuaishouStatus by remember { mutableStateOf("未检查") }
    val scope = rememberCoroutineScope()
    var draft by remember(keywords) { mutableStateOf(keywords) }

    fun authorize(platform: String) {
        val base = apiBaseUrl.trim().trimEnd('/')
        if (base.isBlank()) {
            serverDraft = apiBaseUrl
            apiKeyDraft = apiKey
            editingServer = true
            return
        }
        try {
            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("$base/oauth/$platform/start")))
        } catch (_: Exception) {
            Toast.makeText(context, "无法打开授权页面，请检查服务地址", Toast.LENGTH_LONG).show()
        }
    }

    fun checkAccounts() {
        if (apiBaseUrl.isBlank() || apiKey.isBlank()) {
            syncMessage = "先设置接口服务地址和 API 密钥"
            return
        }
        busy = true
        syncMessage = "正在检查抖音、快手登录状态…"
        scope.launch {
            try {
                val status = fetchPlatformStatus(apiBaseUrl, apiKey)
                douyinStatus = if (status.optJSONObject("douyin")?.optBoolean("authorized") == true) "已登录" else "未登录"
                kuaishouStatus = if (status.optJSONObject("kuaishou")?.optBoolean("authorized") == true) "已登录" else "未登录"
                syncMessage = "账号状态已更新"
            } catch (e: Exception) {
                syncMessage = "检查失败：" + (e.message ?: "连接错误").take(120)
            } finally { busy = false }
        }
    }

    fun collect(platform: String) {
        if (apiBaseUrl.isBlank() || apiKey.isBlank()) {
            syncMessage = "先设置接口服务地址和 API 密钥"
            return
        }
        busy = true
        syncMessage = if (platform == "douyin") "正在搜索抖音视频并读取评论…" else "正在测试快手评论采集通道…"
        scope.launch {
            try {
                val result = runPlatformCollection(apiBaseUrl, apiKey, platform, keywords)
                if (platform == "douyin") {
                    syncMessage = "抖音扫描完成：检查视频 ${result.optInt("videos_checked")} 个，匹配评论 ${result.optInt("comments_matched")} 条，入库 ${result.optInt("leads_saved")} 条"
                } else {
                    syncMessage = result.optString("message", "快手采集通道已测试")
                }
                try {
                    val incoming = fetchServerLeads(apiBaseUrl, apiKey)
                    onServerLeads(incoming)
                } catch (_: Exception) { }
            } catch (e: Exception) {
                syncMessage = "采集测试失败：" + (e.message ?: "接口错误").take(180)
            } finally { busy = false }
        }
    }

    Column(modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        PageTitle("采集任务", "连接服务并授权账号后，搜索黄金、白银求购评论")
        Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(15.dp)) {
            Column(Modifier.padding(15.dp)) {
                Text("平台账号与客户搜索", fontWeight = FontWeight.Bold, color = Ink)
                Spacer(Modifier.height(8.dp))
                Text("抖音：$douyinStatus    快手：$kuaishouStatus", color = Muted, fontSize = 12.sp)
                Text(syncMessage, color = Ink, fontSize = 12.sp)
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(enabled = !busy, onClick = { checkAccounts() }) { Text("检查登录") }
                    Button(enabled = !busy, onClick = {
                        busy = true
                        scope.launch {
                            try {
                                val result = fetchServerLeads(apiBaseUrl, apiKey)
                                onServerLeads(result)
                                syncMessage = "客户刷新完成：${result.size} 条"
                            } catch (e: Exception) { syncMessage = "刷新失败：" + (e.message ?: "连接错误").take(100) }
                            finally { busy = false }
                        }
                    }, colors = ButtonDefaults.buttonColors(containerColor = Ink, contentColor = Gold)) { Text("刷新客户") }
                }
                if (busy) LinearProgressIndicator(Modifier.fillMaxWidth().padding(top = 8.dp))
            }
        }
        Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(15.dp)) {
            Column(Modifier.padding(15.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("接口服务地址", Modifier.weight(1f), fontWeight = FontWeight.Bold, color = Ink)
                    TextButton(onClick = { serverDraft = apiBaseUrl; apiKeyDraft = apiKey; editingServer = true }) { Text(if (apiBaseUrl.isBlank()) "设置" else "修改") }
                }
                Text(apiBaseUrl.ifBlank { "尚未配置货客接口服务" }, color = Muted, fontSize = 11.sp)
            }
        }
        PlatformConnectCard("抖音", "授权后搜索相关视频及评论", douyinStatus, { authorize("douyin") }, { collect("douyin") }, busy)
        PlatformConnectCard("快手", "授权后检查可用评论采集通道", kuaishouStatus, { authorize("kuaishou") }, { collect("kuaishou") }, busy)
        Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(16.dp)) {
            Column(Modifier.padding(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("意向关键词", Modifier.weight(1f), fontWeight = FontWeight.Bold, color = Ink)
                    TextButton(onClick = { editing = true; draft = keywords }) { Text("编辑") }
                }
                Text(keywords.split(",").filter { it.isNotBlank() }.joinToString("  ·  "), color = Muted, fontSize = 12.sp, lineHeight = 21.sp)
                Spacer(Modifier.height(10.dp))
                Text("只保留明确购买、求购、询价或议价的黄金/白银客户；出售、回收、行情闲聊及无关内容排除。", color = Ink, fontSize = 11.sp, lineHeight = 18.sp)
            }
        }
    }
    if (editing) AlertDialog(onDismissRequest = { editing = false }, title = { Text("编辑关键词") },
        text = { OutlinedTextField(draft, { draft = it }, label = { Text("用英文逗号分隔") }, minLines = 4) },
        confirmButton = { TextButton(onClick = { onKeywords(draft); editing = false }) { Text("保存") } },
        dismissButton = { TextButton(onClick = { editing = false }) { Text("取消") } })
    if (editingServer) AlertDialog(onDismissRequest = { editingServer = false }, title = { Text("设置货客接口连接") },
        text = { Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(serverDraft, { serverDraft = it }, label = { Text("HTTPS 服务地址") }, singleLine = true)
            OutlinedTextField(apiKeyDraft, { apiKeyDraft = it }, label = { Text("服务端 API 密钥") }, singleLine = true)
        } },
        confirmButton = { TextButton(onClick = {
            val value = serverDraft.trim().trimEnd('/')
            if (value.startsWith("https://") && apiKeyDraft.isNotBlank()) {
                apiBaseUrl = value
                apiKey = apiKeyDraft.trim()
                prefs.edit().putString("api_base_url", value).putString("api_key", apiKey).apply()
                editingServer = false
                checkAccounts()
            } else Toast.makeText(context, "请输入 HTTPS 服务地址和 API 密钥", Toast.LENGTH_SHORT).show()
        }) { Text("保存") } },
        dismissButton = { TextButton(onClick = { editingServer = false }) { Text("取消") } })
}

@Composable
private fun PlatformConnectCard(name: String, detail: String, status: String, onAuthorize: () -> Unit, onCollect: () -> Unit, busy: Boolean) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 5.dp), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(15.dp)) {
        Column(Modifier.padding(15.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(42.dp).background(Color(0xFFF0F2F5), RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
                    Text(if (name == "抖音") "抖" else "快", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = Ink)
                }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text(name, color = Ink, fontWeight = FontWeight.Bold)
                    Text(detail, color = Muted, fontSize = 11.sp)
                }
                Text(status, color = if (status == "已登录") Green else Muted, fontSize = 11.sp)
            }
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(enabled = !busy, onClick = onAuthorize) { Text("登录账号") }
                Button(enabled = !busy && status == "已登录", onClick = onCollect, colors = ButtonDefaults.buttonColors(containerColor = Ink, contentColor = Gold)) { Text("搜索客户") }
            }
        }
    }
}

@Composable
private fun PlatformCard(name: String, detail: String, status: String, note: String) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 5.dp), colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(15.dp)) {
        Row(Modifier.padding(15.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(42.dp).background(Color(0xFFF0F2F5), RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
                Text(if (name == "抖音") "抖" else "快", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = Ink)
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(name, color = Ink, fontWeight = FontWeight.Bold)
                Text(detail, color = Muted, fontSize = 11.sp); Text(note, color = Muted, fontSize = 10.sp)
            }
            Surface(color = Color(0xFFFFF2DF), shape = CircleShape) {
                Text(status, Modifier.padding(horizontal = 9.dp, vertical = 5.dp), color = Color(0xFF98672D), fontSize = 10.sp)
            }
        }
    }
}

@Composable
private fun SettingsScreen(leads: List<Lead>, modifier: Modifier) {
    val context = LocalContext.current
    Column(modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        PageTitle("设置", "本机数据与软件信息")
        Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.White)) {
            Column(Modifier.padding(16.dp)) {
                Text("数据管理", fontWeight = FontWeight.Bold, color = Ink); Spacer(Modifier.height(8.dp))
                Text("当前保存在本机：${leads.size} 条客户线索。", color = Muted, fontSize = 12.sp); Spacer(Modifier.height(12.dp))
                Button(onClick = {
                    val header = "平台,品类,方向,意向等级,昵称,内容,原始链接,跟进状态,时间"
                    val rows = leads.map { l ->
                        listOf(l.platform, l.product, l.direction, l.level, l.nickname, l.content, l.link, l.status, formatTime(l.createdAt))
                            .joinToString(",") { "\"" + it.replace("\"", "\"\"") + "\"" }
                    }
                    val csv = (listOf(header) + rows).joinToString("\n")
                    val intent = Intent(Intent.ACTION_SEND).apply {
                        type = "text/csv"; putExtra(Intent.EXTRA_SUBJECT, "货客客户线索"); putExtra(Intent.EXTRA_TEXT, csv)
                    }
                    context.startActivity(Intent.createChooser(intent, "导出客户线索"))
                }, colors = ButtonDefaults.buttonColors(containerColor = Ink)) { Text("导出客户 CSV") }
            }
        }
        Card(Modifier.fillMaxWidth().padding(16.dp), colors = CardDefaults.cardColors(containerColor = Color.White)) {
            Column(Modifier.padding(16.dp)) {
                Text("货客 1.0.0", color = Ink, fontWeight = FontWeight.Bold)
                Text("黄金、白银意向客户管理工具", color = Muted, fontSize = 12.sp)
                Text("数据源连接状态以实际平台授权和测试结果为准。", color = Muted, fontSize = 11.sp)
            }
        }
    }
}

@Composable
private fun AddLeadDialog(onDismiss: () -> Unit, onSave: (Lead) -> Unit) {
    var platform by remember { mutableStateOf("抖音") }
    var product by remember { mutableStateOf("黄金") }
    var direction by remember { mutableStateOf("买入") }
    var level by remember { mutableStateOf("高意向") }
    var nickname by remember { mutableStateOf("") }
    var content by remember { mutableStateOf("") }
    var link by remember { mutableStateOf("") }
    AlertDialog(onDismissRequest = onDismiss, title = { Text("录入客户线索") },
        text = {
            Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState())) {
                Text("平台", color = Muted, fontSize = 11.sp); ChoiceRow(listOf("抖音", "快手"), platform) { platform = it }
                Text("品类", color = Muted, fontSize = 11.sp); ChoiceRow(listOf("黄金", "白银"), product) { product = it }
                Text("交易方向", color = Muted, fontSize = 11.sp); ChoiceRow(listOf("买入", "卖出"), direction) { direction = it }
                Text("意向等级", color = Muted, fontSize = 11.sp); ChoiceRow(listOf("高意向", "中意向"), level) { level = it }
                OutlinedTextField(nickname, { nickname = it }, label = { Text("用户昵称（选填）") }, singleLine = true)
                OutlinedTextField(content, { content = it }, label = { Text("明确表达的意向内容") }, minLines = 3)
                OutlinedTextField(link, { link = it }, label = { Text("原始视频/评论链接（选填）") }, singleLine = true)
            }
        },
        confirmButton = { TextButton(enabled = content.isNotBlank(), onClick = {
            onSave(Lead(System.currentTimeMillis().toString(), platform, product, direction, level,
                nickname.trim(), content.trim(), link.trim(), "待跟进", System.currentTimeMillis()))
        }) { Text("保存") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("取消") } })
}

@Composable
private fun ChoiceRow(options: List<String>, selected: String, onSelect: (String) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(vertical = 5.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        options.forEach { option -> FilterChip(selected == option, { onSelect(option) }, label = { Text(option, fontSize = 11.sp) }) }
    }
}

@Composable
private fun LeadDetailDialog(lead: Lead, onDismiss: () -> Unit, onStatus: (String) -> Unit) {
    AlertDialog(onDismissRequest = onDismiss, title = { Text(lead.nickname.ifBlank { "客户详情" }) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("${lead.platform} · ${lead.product} · ${lead.direction} · ${lead.level}", color = Gold, fontSize = 12.sp)
                Text(lead.content, color = Ink, fontSize = 13.sp)
                if (lead.link.isNotBlank()) Text(lead.link, color = Muted, fontSize = 10.sp)
                Text("当前状态：${lead.status}", color = Muted, fontSize = 11.sp)
            }
        },
        confirmButton = { TextButton(onClick = { onStatus(if (lead.status == "已跟进") "待跟进" else "已跟进") }) { Text(if (lead.status == "已跟进") "标记待跟进" else "标记已跟进") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("关闭") } })
}

@Composable
private fun EmptyState(title: String, detail: String) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 30.dp, vertical = 42.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.size(58.dp).background(Color(0xFFE8EDF1), CircleShape), contentAlignment = Alignment.Center) {
            Text("客", color = Muted, fontSize = 23.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.height(12.dp)); Text(title, color = Ink, fontWeight = FontWeight.SemiBold)
        Spacer(Modifier.height(5.dp)); Text(detail, color = Muted, fontSize = 11.sp)
    }
}

private fun formatTime(time: Long): String = SimpleDateFormat("MM-dd HH:mm", Locale.CHINA).format(Date(time))
