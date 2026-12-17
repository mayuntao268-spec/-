package cn.wentian.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlin.math.sin
import kotlin.random.Random

private val Ink = Color(0xFF160D0B)
private val Gold = Color(0xFFE4C28A)
private val Cream = Color(0xFFF1E2C4)
private val Muted = Color(0xFFB69A78)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = android.graphics.Color.rgb(22, 13, 11)
        window.navigationBarColor = android.graphics.Color.rgb(22, 13, 11)
        setContent { WenTianApp() }
    }
}

@Composable
fun WenTianApp() {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("wentian_records", android.content.Context.MODE_PRIVATE) }
    var page by remember { mutableIntStateOf(0) }
    var incenseStage by remember { mutableIntStateOf(0) }
    var prayer by remember { mutableStateOf("") }
    var savedPrayer by remember { mutableStateOf(prefs.getString("prayer", "") ?: "") }
    var drawing by remember { mutableStateOf(false) }
    var drawNo by remember { mutableIntStateOf(prefs.getInt("last_draw", 0)) }
    var history by remember { mutableStateOf(prefs.getString("history", "") ?: "") }
    var name by remember { mutableStateOf(prefs.getString("birth_name", "") ?: "") }
    var birth by remember { mutableStateOf(prefs.getString("birth_date", "") ?: "") }

    LaunchedEffect(drawing) {
        if (drawing) {
            delay(1900)
            drawNo = Random.nextInt(1, 101)
            prefs.edit().putInt("last_draw", drawNo).apply()
            val line = "第${drawNo}签 · ${fortuneGrade(drawNo)}"
            history = (listOf(line) + history.lines().filter { it.isNotBlank() }).take(20).joinToString("\n")
            prefs.edit().putString("history", history).apply()
            drawing = false
        }
    }

    MaterialTheme(colorScheme = darkColorScheme(background = Ink, surface = Color(0xFF2B1712), primary = Gold, onPrimary = Ink, onSurface = Cream, onBackground = Cream)) {
        Column(
            Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xFF100907), Color(0xFF2A1510), Color(0xFF130B09))))
                .verticalScroll(rememberScrollState()).padding(horizontal = 18.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Spacer(Modifier.height(22.dp))
            Text("問 天", color = Gold, fontSize = 30.sp, fontWeight = FontWeight.Bold, letterSpacing = 12.sp)
            Text("一念至诚 · 心有所向", color = Muted, fontSize = 11.sp, letterSpacing = 3.sp)
            Spacer(Modifier.height(20.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                NavItem("祈愿", page == 0, Modifier.weight(1f)) { page = 0 }
                NavItem("求签", page == 1, Modifier.weight(1f)) { page = 1 }
                NavItem("命理", page == 2, Modifier.weight(1f)) { page = 2 }
                NavItem("记录", page == 3, Modifier.weight(1f)) { page = 3 }
            }
            Spacer(Modifier.height(22.dp))
            when (page) {
                0 -> {
                    SectionTitle("敬香祈愿", "净手 · 静心 · 敬香")
                    IncenseAltar(incenseStage >= 1)
                    Text(when (incenseStage) {
                        0 -> "静心片刻，将心愿默念于心"
                        1 -> "三炷清香已燃，请举香敬礼"
                        2 -> "敬香礼成，愿心安住"
                        else -> "祈愿已记录，愿你行事有定"
                    }, color = Gold, fontSize = 13.sp)
                    Spacer(Modifier.height(14.dp))
                    when (incenseStage) {
                        0 -> GoldButton("点燃三炷香") { incenseStage = 1 }
                        1 -> GoldButton("合掌敬香 · 完成礼敬") { incenseStage = 2 }
                        else -> GoldButton("重新开始敬香") { incenseStage = 0 }
                    }
                    Spacer(Modifier.height(22.dp))
                    Text("写下此刻心愿", color = Cream, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = prayer, onValueChange = { prayer = it }, modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text("愿心有所寄，行有所向……", color = Muted) }, minLines = 2, maxLines = 4,
                        colors = fieldColors()
                    )
                    Spacer(Modifier.height(10.dp))
                    GoldButton("保存祈愿") {
                        if (prayer.isNotBlank()) {
                            savedPrayer = prayer.trim()
                            prefs.edit().putString("prayer", savedPrayer).apply()
                            prayer = ""
                        }
                    }
                    if (savedPrayer.isNotBlank()) {
                        Spacer(Modifier.height(12.dp))
                        InfoPanel("最近一次祈愿", savedPrayer)
                    }
                }
                1 -> {
                    SectionTitle("诚心求签", "心诚则灵 · 随缘得签")
                    StickJarScene(drawing)
                    if (drawing) Text("签筒轻摇，静候一签……", color = Gold, fontSize = 14.sp)
                    else if (drawNo > 0) FortuneSlip(drawNo)
                    else Text("先静心，再摇签；一签一念，随缘观照。", color = Muted, fontSize = 12.sp)
                    Spacer(Modifier.height(16.dp))
                    GoldButton(if (drawing) "签筒摇动中…" else "摇签求签") {
                        if (!drawing) { drawing = true; drawNo = 0 }
                    }
                    Spacer(Modifier.height(10.dp))
                    QuietButton("返回祈愿") { page = 0 }
                }
                2 -> {
                    SectionTitle("命理参详", "认识自己 · 不替你决定人生")
                    InfoPanel("出生资料", "填写资料仅保存在本机。当前版本提供基础信息入口，尚未接入可靠历法排盘。")
                    Spacer(Modifier.height(12.dp))
                    OutlinedTextField(value = name, onValueChange = { name = it }, modifier = Modifier.fillMaxWidth(), label = { Text("称呼（可选）") }, singleLine = true, colors = fieldColors())
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(value = birth, onValueChange = { birth = it }, modifier = Modifier.fillMaxWidth(), label = { Text("出生日期 YYYY-MM-DD") }, singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), colors = fieldColors())
                    Spacer(Modifier.height(10.dp))
                    GoldButton("保存出生资料") { prefs.edit().putString("birth_name", name).putString("birth_date", birth).apply() }
                    Spacer(Modifier.height(16.dp))
                    listOf(
                        "生肖与星座" to "需要完整出生日期；本版暂不输出未经校验的生肖/星座结果。",
                        "八字参详" to "尚未接入可靠的节气、时区与历法算法，暂不生成八字。",
                        "姻缘 · 财运 · 事业" to "此处预留独立专题入口。内容仅作传统文化与自我反思，不作现实决策依据。"
                    ).forEach { (title, body) -> InfoPanel(title, body); Spacer(Modifier.height(10.dp)) }
                }
                else -> {
                    SectionTitle("心愿与求签记录", "只保存在这台设备")
                    InfoPanel("最近祈愿", if (savedPrayer.isBlank()) "暂无祈愿记录" else savedPrayer)
                    Spacer(Modifier.height(12.dp))
                    InfoPanel("求签记录", if (history.isBlank()) "暂无抽签记录" else history)
                    Spacer(Modifier.height(12.dp))
                    QuietButton("清空本机记录") {
                        history = ""; savedPrayer = ""; drawNo = 0
                        prefs.edit().remove("history").remove("prayer").remove("last_draw").apply()
                    }
                }
            }
            Spacer(Modifier.height(22.dp))
            Text("传统文化体验 · 不作现实决策依据", color = Color(0xFF80664F), fontSize = 10.sp)
            Spacer(Modifier.height(20.dp))
        }
    }
}

@Composable private fun fieldColors() = OutlinedTextFieldDefaults.colors(
    focusedTextColor = Cream, unfocusedTextColor = Cream, focusedBorderColor = Gold,
    unfocusedBorderColor = Muted, focusedLabelColor = Gold, unfocusedLabelColor = Muted, cursorColor = Gold
)

@Composable private fun SectionTitle(title: String, subtitle: String) {
    Text(title, color = Cream, fontSize = 23.sp, fontWeight = FontWeight.SemiBold)
    Spacer(Modifier.height(5.dp))
    Text(subtitle, color = Muted, fontSize = 12.sp, letterSpacing = 2.sp)
    Spacer(Modifier.height(12.dp))
}

@Composable private fun NavItem(text: String, selected: Boolean, modifier: Modifier, click: () -> Unit) {
    Box(modifier.background(
        if (selected) Brush.verticalGradient(listOf(Color(0xFF754329), Color(0xFF492419)))
        else Brush.verticalGradient(listOf(Color(0x442D1B14), Color(0x33201410))),
        RoundedCornerShape(20.dp)
    ).clickable { click() }.padding(vertical = 11.dp), contentAlignment = Alignment.Center) {
        Text(text, color = if (selected) Gold else Muted, fontSize = 13.sp)
    }
}

@Composable private fun IncenseAltar(lit: Boolean) {
    val transition = rememberInfiniteTransition(label = "incense")
    val phase by transition.animateFloat(0f, 1f, infiniteRepeatable(tween(3600, easing = LinearEasing)), label = "smoke")
    Canvas(Modifier.fillMaxWidth().height(300.dp)) {
        val w = size.width; val h = size.height
        drawRect(Brush.verticalGradient(listOf(Color(0xFF321A13), Color(0xFF170D0A))))
        drawCircle(Color(0x337F4B2B), w*.34f, Offset(w*.5f,h*.40f))
        drawRoundRect(Color(0xFF54251A), Offset(w*.055f,h*.04f), Size(w*.105f,h*.73f), androidx.compose.ui.geometry.CornerRadius(9f))
        drawRoundRect(Color(0xFF54251A), Offset(w*.84f,h*.04f), Size(w*.105f,h*.73f), androidx.compose.ui.geometry.CornerRadius(9f))
        drawRoundRect(Color(0xFF8E5A32), Offset(w*.04f,h*.035f), Size(w*.92f,h*.035f), androidx.compose.ui.geometry.CornerRadius(8f))
        drawLine(Color(0xFFB17C48), Offset(w*.11f,h*.12f), Offset(w*.11f,h*.62f), 3f)
        drawLine(Color(0xFFB17C48), Offset(w*.89f,h*.12f), Offset(w*.89f,h*.62f), 3f)
        drawRoundRect(Color(0xFF4A2118), Offset(w*.08f,h*.70f), Size(w*.84f,h*.14f), androidx.compose.ui.geometry.CornerRadius(12f))
        drawRoundRect(Color(0xFFC18A4B), Offset(w*.08f,h*.70f), Size(w*.84f,h*.018f), androidx.compose.ui.geometry.CornerRadius(6f))
        drawOval(Color(0xFFB27B40), Offset(w*.28f,h*.58f), Size(w*.44f,h*.19f))
        drawRoundRect(Brush.verticalGradient(listOf(Color(0xFFC18B4D),Color(0xFF6B3E22))), Offset(w*.31f,h*.60f), Size(w*.38f,h*.15f), androidx.compose.ui.geometry.CornerRadius(25f))
        drawOval(Color(0xFF28150F), Offset(w*.32f,h*.585f), Size(w*.36f,h*.045f))
        for (i in 0..2) {
            val x = w*(.43f+i*.07f)
            drawLine(Color(0xFFE1C18C), Offset(x,h*.31f), Offset(x,h*.61f), 4.5f)
            if (lit) {
                drawCircle(Color(0xFFFF9A42), 5.5f, Offset(x,h*.305f))
                drawCircle(Color(0xFFFFD18A), 2.5f, Offset(x,h*.30f))
                for (j in 0..4) {
                    val t = (phase+j*.2f)%1f
                    val sway = sin((phase*5+j*1.8).toDouble()).toFloat()*w*.018f
                    drawCircle(Color.White.copy(alpha=(1f-t)*.19f), w*(.009f+t*.012f), Offset(x+sway,h*(.29f-t*.22f)))
                }
            }
        }
        drawLine(Color(0x557F482C), Offset(w*.07f,h*.87f), Offset(w*.93f,h*.87f), 2f)
    }
    if (!lit) Text("三炷清香 · 静候点燃", color = Gold, fontSize = 11.sp)
}

@Composable private fun StickJarScene(shaking: Boolean) {
    val transition = rememberInfiniteTransition(label = "jar")
    val phase by transition.animateFloat(0f, 1f, infiniteRepeatable(tween(420, easing = LinearEasing)), label = "motion")
    Canvas(Modifier.fillMaxWidth().height(285.dp)) {
        val w=size.width; val h=size.height
        drawCircle(Color(0x227F4B2B),w*.37f,Offset(w*.5f,h*.50f))
        drawRoundRect(Brush.verticalGradient(listOf(Color(0xFFB15C31),Color(0xFF672819),Color(0xFF3B1711))),Offset(w*.23f,h*.31f),Size(w*.54f,h*.52f),androidx.compose.ui.geometry.CornerRadius(38f))
        drawRoundRect(Color(0xFFCB9A56),Offset(w*.215f,h*.29f),Size(w*.57f,h*.075f),androidx.compose.ui.geometry.CornerRadius(20f))
        drawOval(Color(0xFF26100C),Offset(w*.25f,h*.27f),Size(w*.50f,h*.10f))
        drawOval(Color(0xFF9C6338),Offset(w*.29f,h*.285f),Size(w*.42f,h*.055f))
        drawRoundRect(Color(0xFFB77D43),Offset(w*.34f,h*.80f),Size(w*.32f,h*.045f),androidx.compose.ui.geometry.CornerRadius(10f))
        for (i in 0..16) {
            val baseX=w*(.31f+(i%9)*.047f)
            val sway=if(shaking) sin((phase*6+i*.8).toDouble()).toFloat()*w*.022f else 0f
            val top=if(shaking) h*(.045f+(i%4)*.018f) else h*(.09f+(i%3)*.018f)
            drawLine(Color(0xFFE8D7B5),Offset(baseX+sway,h*.58f),Offset(baseX+sway,top),4.2f)
            drawCircle(Color(0xFFC39A61),2.4f,Offset(baseX+sway,top))
        }
        drawLine(Color(0xFFE0B56E),Offset(w*.25f,h*.43f),Offset(w*.75f,h*.43f),2f)
        drawLine(Color(0xFFE0B56E),Offset(w*.25f,h*.70f),Offset(w*.75f,h*.70f),2f)
    }
}

private fun fortuneGrade(n: Int): String = when {
    n % 12 == 0 || n % 11 == 0 -> "上上签"
    n % 4 == 0 || n % 5 == 0 -> "中吉签"
    n % 3 == 0 -> "上吉签"
    else -> "平签"
}

@Composable private fun FortuneSlip(number: Int) {
    val verses = listOf("云开月明，所求渐成。","守得云开，静待花开。","春风入户，万事渐兴。","行稳致远，勿急勿躁。","心灯不灭，前路自明。","山重水复，终见新途。")
    Column(Modifier.fillMaxWidth(.88f).background(
        Brush.verticalGradient(listOf(Color(0xFFF4E4BF),Color(0xFFD6B47B))),RoundedCornerShape(8.dp)
    ).padding(horizontal=22.dp,vertical=20.dp), horizontalAlignment=Alignment.CenterHorizontally) {
        Text("问天灵签",color=Color(0xFF85512D),fontSize=11.sp,letterSpacing=3.sp)
        Spacer(Modifier.height(7.dp))
        Text("第${number}签",color=Color(0xFF57291A),fontSize=25.sp,fontWeight=FontWeight.Bold)
        Text(fortuneGrade(number),color=Color(0xFF9A4A25),fontSize=14.sp)
        Spacer(Modifier.height(12.dp))
        Text(verses[(number-1)%verses.size],color=Color(0xFF4A281B),fontSize=18.sp,fontWeight=FontWeight.SemiBold)
        Spacer(Modifier.height(10.dp))
        Text("签意：以耐心面对变化，以行动回应愿望。遇事多求证，重要决定仍应结合现实情况。",color=Color(0xFF684B35),fontSize=12.sp,lineHeight=19.sp)
        Spacer(Modifier.height(8.dp))
        Text("传统文化体验签 · 非真实预测",color=Color(0xFF8A6848),fontSize=10.sp)
    }
}

@Composable private fun InfoPanel(title: String, body: String) {
    Column(Modifier.fillMaxWidth().background(Color(0x553D241A),RoundedCornerShape(12.dp)).padding(15.dp)) {
        Text(title,color=Gold,fontSize=14.sp,fontWeight=FontWeight.SemiBold)
        Spacer(Modifier.height(6.dp))
        Text(body,color=Cream,fontSize=12.sp,lineHeight=19.sp)
    }
}

@Composable private fun GoldButton(text: String, click: () -> Unit) {
    Box(Modifier.fillMaxWidth().height(49.dp).background(
        Brush.horizontalGradient(listOf(Color(0xFF8A4D29),Color(0xFFE0BD78),Color(0xFF8A4D29))),RoundedCornerShape(25.dp)
    ).clickable { click() },contentAlignment=Alignment.Center) {
        Text(text,color=Color(0xFF2A120D),fontSize=14.sp,fontWeight=FontWeight.Bold,letterSpacing=1.sp)
    }
}

@Composable private fun QuietButton(text: String, click: () -> Unit) {
    Box(Modifier.fillMaxWidth().height(45.dp).background(Color(0x442D1A14),RoundedCornerShape(23.dp)).clickable { click() },contentAlignment=Alignment.Center) {
        Text(text,color=Muted,fontSize=13.sp)
    }
}
