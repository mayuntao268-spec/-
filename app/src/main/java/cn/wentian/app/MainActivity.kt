package cn.wentian.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.sin

class MainActivity : ComponentActivity() {
 override fun onCreate(savedInstanceState: Bundle?) { super.onCreate(savedInstanceState); setContent { WenTianApp() } }
}
@Composable fun WenTianApp() {
 var page by remember { mutableIntStateOf(0) }
 var lit by remember { mutableStateOf(false) }
 var drawn by remember { mutableStateOf(false) }
 val bg = Brush.verticalGradient(listOf(Color(0xFF160D0B), Color(0xFF3B1712), Color(0xFF100B0A)))
 MaterialTheme {
  Column(Modifier.fillMaxSize().background(bg).padding(horizontal=22.dp), horizontalAlignment=Alignment.CenterHorizontally) {
   Spacer(Modifier.height(28.dp))
   androidx.compose.material3.Text("問 天", color=Color(0xFFE9C98A), fontSize=30.sp, fontWeight=FontWeight.Bold, letterSpacing=8.sp)
   androidx.compose.material3.Text("一念至诚 · 心有所向", color=Color(0xFFBDA17A), fontSize=12.sp, letterSpacing=3.sp)
   Spacer(Modifier.height(24.dp))
   if(page==0) {
    androidx.compose.material3.Text("敬香祈愿", color=Color(0xFFF0D7A6), fontSize=24.sp, fontWeight=FontWeight.SemiBold)
    androidx.compose.material3.Text("静心凝神，诚心祈愿", color=Color(0xFFBCA58A), fontSize=13.sp)
    IncenseScene(lit)
    androidx.compose.material3.Text(if(lit) "香已点燃，愿心安住" else "点击下方按钮，点燃三炷清香", color=Color(0xFFE5C99C), fontSize=14.sp)
    Spacer(Modifier.height(18.dp))
    GoldButton(if(lit) "香火静燃中" else "点燃三炷香") { lit=true }
    Spacer(Modifier.height(12.dp))
    GoldButton("前往抽签") { page=1; lit=false }
   } else {
    androidx.compose.material3.Text("诚心求签", color=Color(0xFFF0D7A6), fontSize=24.sp, fontWeight=FontWeight.SemiBold)
    androidx.compose.material3.Text("心诚则灵 · 随缘得签", color=Color(0xFFBCA58A), fontSize=13.sp)
    Box(Modifier.fillMaxWidth().weight(1f), contentAlignment=Alignment.Center) {
     Canvas(Modifier.fillMaxWidth().height(300.dp)) {
      val w=size.width; val h=size.height
      drawRoundRect(Color(0xFF6D2719), Offset(w*.24f,h*.27f), Size(w*.52f,h*.56f), androidx.compose.ui.geometry.CornerRadius(34f))
      drawRoundRect(Color(0xFFC58B42), Offset(w*.27f,h*.30f), Size(w*.46f,h*.08f), androidx.compose.ui.geometry.CornerRadius(12f))
      for(i in 0..7) { val x=w*(.31f+i*.052f); drawLine(Color(0xFFE9D19A), Offset(x,h*.08f), Offset(x,h*.55f), 5f) }
      drawOval(Color(0xFF32130F), Offset(w*.25f,h*.22f), Size(w*.50f,h*.12f))
     }
     if(drawn) androidx.compose.material3.Text("第十八签\n上上签\n云开月明，所求渐成。", color=Color(0xFF5A2618), fontSize=21.sp, lineHeight=34.sp, fontWeight=FontWeight.Bold, modifier=Modifier.background(Color(0xFFF0D9A9), RoundedCornerShape(12.dp)).padding(24.dp))
    }
    GoldButton(if(drawn) "重新求签" else "摇签求签") { drawn=!drawn }
    Spacer(Modifier.height(12.dp))
    GoldButton("返回上香") { page=0 }
   }
   Spacer(Modifier.weight(1f))
   Row(Modifier.fillMaxWidth().padding(vertical=18.dp), horizontalArrangement=Arrangement.SpaceEvenly) {
    androidx.compose.material3.Text("上香", color=if(page==0) Color(0xFFFFD98D) else Color(0xFF9A8068), modifier=Modifier.clickable { page=0 })
    androidx.compose.material3.Text("求签", color=if(page==1) Color(0xFFFFD98D) else Color(0xFF9A8068), modifier=Modifier.clickable { page=1 })
   }
  }
 }
}
@Composable fun IncenseScene(lit:Boolean) {
 val inf= rememberInfiniteTransition(label="smoke")
 val phase by inf.animateFloat(0f,1f,infiniteRepeatable(tween(2600,easing=LinearEasing)),label="phase")
 Box(Modifier.fillMaxWidth().height(330.dp), contentAlignment=Alignment.Center) {
  Canvas(Modifier.fillMaxSize()) {
   val w=size.width; val h=size.height
   drawCircle(Color(0x22F5B85F), radius=w*.40f, center=Offset(w*.5f,h*.47f))
   drawRoundRect(Color(0xFF6A321F), Offset(w*.18f,h*.67f), Size(w*.64f,h*.20f), androidx.compose.ui.geometry.CornerRadius(28f))
   drawRoundRect(Color(0xFFC18B48), Offset(w*.18f,h*.67f), Size(w*.64f,h*.035f), androidx.compose.ui.geometry.CornerRadius(8f))
   for(i in 0..2) {
    val x=w*(.39f+i*.11f)
    drawLine(Color(0xFFB9824C),Offset(x,h*.24f),Offset(x,h*.68f),7f)
    if(lit) {
     drawCircle(Color(0xFFFFA33A),10f,Offset(x,h*.235f))
     for(j in 0..3) {
      val t=(phase+j*.22f)%1f
      val y=h*(.22f-t*.20f)
      val sway=sin((phase*6+j).toDouble()).toFloat()*10f
      drawCircle(Color.White.copy(alpha=(1-t)*.24f), radius=7f+(1-t)*13f, center=Offset(x+sway,y))
     }
    }
   }
  }
  if(!lit) androidx.compose.material3.Text("三炷清香", color=Color(0xFFD8B98B), fontSize=13.sp)
 }
}
@Composable fun GoldButton(label:String,onClick:()->Unit) {
 Box(Modifier.fillMaxWidth().height(50.dp).background(Brush.horizontalGradient(listOf(Color(0xFF8C542C),Color(0xFFD7AE68),Color(0xFF8C542C))),RoundedCornerShape(25.dp)).clickable(onClick=onClick), contentAlignment=Alignment.Center) {
  androidx.compose.material3.Text(label,color=Color(0xFF2C130D),fontSize=16.sp,fontWeight=FontWeight.Bold,letterSpacing=2.sp)
 }
}
