package com.dreamworld.sleep

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay

private val night = Color(0xFF101A3A)
private val gold = Color(0xFFFFD98A)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val prefs = getSharedPreferences("dream-save", MODE_PRIVATE)
        setContent {
            var crystals by remember { mutableIntStateOf(prefs.getInt("crystals", 12)) }
            var seeds by remember { mutableIntStateOf(prefs.getInt("seeds", 2)) }
            var minutes by remember { mutableIntStateOf(prefs.getInt("minutes", 0)) }
            var sleeping by remember { mutableStateOf(false) }
            var garden by remember { mutableIntStateOf(prefs.getInt("garden", 1)) }
            var tab by remember { mutableStateOf("卧室") }
            var seconds by remember { mutableIntStateOf(0) }
            LaunchedEffect(sleeping) {
                while (sleeping) {
                    delay(1000)
                    seconds++
                    if (seconds % 60 == 0) {
                        minutes++
                        crystals += 1
                        prefs.edit().putInt("minutes", minutes).putInt("crystals", crystals).apply()
                    }
                }
            }
            MaterialTheme(colorScheme = darkColorScheme(primary = gold, background = night, surface = Color(0xFF202B50))) {
                Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xFF101A3A), Color(0xFF283B67), Color(0xFF725C83))))) {
                    Column(Modifier.fillMaxSize().padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Column {
                                Text("DREAM WORLD", color = gold, fontSize = 12.sp, letterSpacing = 3.sp, fontWeight = FontWeight.Bold)
                                Text("睡梦世界", color = Color.White, fontSize = 27.sp, fontWeight = FontWeight.Bold)
                            }
                            Column(horizontalAlignment = Alignment.End) {
                                Text("✧ $crystals 水晶", color = gold, fontWeight = FontWeight.SemiBold)
                                Text("❀ $seeds 种子", color = Color(0xFFB7F0D0), fontSize = 13.sp)
                            }
                        }
                        Spacer(Modifier.height(18.dp))
                        if (tab == "卧室") {
                            Bedroom(sleeping)
                            Spacer(Modifier.height(12.dp))
                            Text(if (sleeping) "晚安，正在积累梦境能量…" else "夜色正好，准备进入梦乡？", color = Color.White, fontSize = 16.sp)
                            Text("%02d:%02d".format(minutes, seconds % 60), color = gold, fontSize = 34.sp, fontWeight = FontWeight.Light)
                            Button(onClick = { sleeping = !sleeping }, colors = ButtonDefaults.buttonColors(containerColor = if (sleeping) Color(0xFF59698C) else Color(0xFFE7B96D), contentColor = night)) {
                                Text(if (sleeping) "结束睡眠" else "开始睡觉", fontWeight = FontWeight.Bold)
                            }
                            Text("每累计 1 分钟，获得 1 颗水晶", color = Color.White.copy(alpha=.65f), fontSize = 12.sp)
                        } else if (tab == "花园") {
                            Garden(garden)
                            Spacer(Modifier.height(16.dp))
                            Text("梦境花园 · 第 $garden 级", color = Color.White, fontSize = 21.sp, fontWeight = FontWeight.Bold)
                            Text("用种子培育会发光的梦境植物", color = Color.White.copy(alpha=.7f))
                            Spacer(Modifier.height(14.dp))
                            Button(onClick = { if (seeds > 0) { seeds--; garden++; prefs.edit().putInt("seeds",seeds).putInt("garden",garden).apply() } }, enabled = seeds > 0) { Text("种下一颗种子（剩余 $seeds）") }
                            Button(onClick = { if (crystals >= 5) { crystals-=5; seeds++; prefs.edit().putInt("crystals",crystals).putInt("seeds",seeds).apply() } }, colors=ButtonDefaults.buttonColors(containerColor=Color(0xFF546A91))) { Text("用 5 水晶兑换种子") }
                        } else {
                            Text("梦境小屋", color=Color.White,fontSize=24.sp,fontWeight=FontWeight.Bold)
                            Spacer(Modifier.height(24.dp))
                            listOf("月光窗帘","云朵枕头","星星夜灯").forEachIndexed { i, item ->
                                Card(Modifier.fillMaxWidth().padding(vertical=6.dp), colors=CardDefaults.cardColors(containerColor=Color.White.copy(alpha=.12f))) {
                                    Row(Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement=Arrangement.SpaceBetween, verticalAlignment=Alignment.CenterVertically) {
                                        Text(listOf("🌙","☁️","✨")[i]+"  "+item, color=Color.White)
                                        Button(onClick={ if(crystals>=8){crystals-=8;prefs.edit().putInt("crystals",crystals).apply()} }, enabled=crystals>=8) { Text("8 水晶") }
                                    }
                                }
                            }
                            Text("家具购买为体验版占位，后续版本扩展。", color=Color.White.copy(alpha=.6f), fontSize=12.sp)
                        }
                        Spacer(Modifier.weight(1f))
                        Row(Modifier.fillMaxWidth().background(Color(0x55202B50), RoundedCornerShape(22.dp)).padding(8.dp), horizontalArrangement=Arrangement.SpaceEvenly) {
                            listOf("卧室","花园","小屋").forEach { label ->
                                Text(label, color=if(tab==label) gold else Color.White.copy(alpha=.7f), fontWeight=FontWeight.Bold, modifier=Modifier.clickable { tab=label }.padding(12.dp))
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Bedroom(sleeping: Boolean) {
    Box(Modifier.fillMaxWidth().height(330.dp).background(Brush.verticalGradient(listOf(Color(0xFF202C55),Color(0xFF39476D),Color(0xFF6C627D))), RoundedCornerShape(28.dp))) {
        Canvas(Modifier.fillMaxSize()) {
            for (i in 0 until 48) {
                val x = ((i * 97) % size.width.toInt()).toFloat()
                val y = ((i * 53) % 190).toFloat()
                drawCircle(Color.White.copy(alpha=.35f + (i%4)*.12f), if(i%7==0) 2.4f else 1.2f, Offset(x,y))
            }
            drawCircle(Color(0xFFFFE9B5), 34f, Offset(size.width*.78f,size.height*.19f))
            drawCircle(Color(0xFF28385F), 30f, Offset(size.width*.81f,size.height*.16f))
        }
        Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(horizontal=22.dp)) {
            Text("窗外 · 月光森林", color=Color.White.copy(alpha=.65f), fontSize=12.sp)
            Spacer(Modifier.height(18.dp))
            Box(Modifier.fillMaxWidth().height(125.dp).background(Color(0xFF8A6D75), RoundedCornerShape(topStart=26.dp,topEnd=26.dp))) {
                Box(Modifier.fillMaxWidth().height(88.dp).align(Alignment.BottomCenter).padding(10.dp).background(Color(0xFFE7D8CF), RoundedCornerShape(20.dp)))
                Box(Modifier.size(76.dp,54.dp).align(Alignment.CenterStart).offset(x=30.dp,y=(-22).dp).background(Color(0xFFFFE7D1), RoundedCornerShape(24.dp)))
                Text(if(sleeping) "😴" else "🙂", fontSize=56.sp, modifier=Modifier.align(Alignment.Center).offset(y=(-35).dp))
                Box(Modifier.fillMaxWidth().height(38.dp).align(Alignment.BottomCenter).padding(horizontal=16.dp).background(Color(0xFF8FA5C4), RoundedCornerShape(20.dp)))
            }
            Spacer(Modifier.height(14.dp))
        }
    }
}

@Composable
private fun Garden(level: Int) {
    Box(Modifier.fillMaxWidth().height(330.dp).background(Brush.verticalGradient(listOf(Color(0xFF344F69),Color(0xFF6B9B83),Color(0xFFB5B889))),RoundedCornerShape(28.dp))) {
        Canvas(Modifier.fillMaxSize()) {
            drawCircle(Color(0xFFFFE6A6), 30f, Offset(size.width*.78f,size.height*.18f))
            for(i in 0 until (level+4).coerceAtMost(18)) {
                val x = size.width*(.12f + (i%6)*.15f)
                val y = size.height*(.65f + (i/6)*.08f)
                drawLine(Color(0xFF355D49), Offset(x,y), Offset(x,y-35f-(i%3)*10), 5f)
                drawCircle(listOf(Color(0xFFFFD6E7),Color(0xFFFFE7A8),Color(0xFFD8D1FF))[i%3], 12f, Offset(x,y-42f-(i%3)*10))
            }
        }
        Text("✦ 梦境花园 ✦", color=Color.White, fontSize=22.sp, fontWeight=FontWeight.Bold, modifier=Modifier.align(Alignment.TopCenter).padding(20.dp))
    }
}
