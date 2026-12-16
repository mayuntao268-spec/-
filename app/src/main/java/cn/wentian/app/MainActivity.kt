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
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlin.math.sin
import kotlin.random.Random

class MainActivity:ComponentActivity(){override fun onCreate(savedInstanceState:Bundle?){super.onCreate(savedInstanceState);window.statusBarColor=android.graphics.Color.rgb(24,12,10);window.navigationBarColor=android.graphics.Color.rgb(24,12,10);setContent{WenTianApp()}}}
private val gold=Color(0xFFE7C68B)
private val muted=Color(0xFFC1A27B)
@Composable fun WenTianApp(){
 var page by remember{mutableIntStateOf(0)}
 var lit by remember{mutableStateOf(false)}
 var stage by remember{mutableIntStateOf(0)}
 var shaking by remember{mutableStateOf(false)}
 var draw by remember{mutableIntStateOf(0)}
 MaterialTheme{
  Column(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xFF120B09),Color(0xFF351711),Color(0xFF190D0B)))).padding(horizontal=20.dp),horizontalAlignment=Alignment.CenterHorizontally){
   Spacer(Modifier.height(20.dp))
   Text("問 天",color=gold,fontSize=30.sp,fontWeight=FontWeight.Bold,letterSpacing=10.sp)
   Text("一念至诚 · 心有所向",color=muted,fontSize=11.sp,letterSpacing=3.sp)
   Spacer(Modifier.height(20.dp))
   Row(horizontalArrangement=Arrangement.spacedBy(12.dp)){Pill("敬香祈愿",page==0){page=0};Pill("诚心求签",page==1){page=1}}
   Spacer(Modifier.height(18.dp))
   if(page==0){
    Text("敬香祈愿",color=Color(0xFFF4DDAF),fontSize=23.sp,fontWeight=FontWeight.SemiBold)
    Text("净手 · 静心 · 敬香",color=muted,fontSize=12.sp)
    IncenseScene(lit)
    Text(if(stage==0)"静心片刻，将心愿默念于心" else if(stage==1)"三炷清香已燃，愿心安住" else "礼敬已毕，愿所求皆有回响",color=gold,fontSize=13.sp)
    Spacer(Modifier.height(14.dp))
    GoldButton(if(!lit)"点燃三炷香" else if(stage==1)"完成敬香" else "重新敬香"){if(!lit){lit=true;stage=1}else if(stage==1){stage=2}else{lit=false;stage=0}}
    Spacer(Modifier.height(10.dp));GoldButton("前往抽签"){page=1}
   }else{
    Text("诚心求签",color=Color(0xFFF4DDAF),fontSize=23.sp,fontWeight=FontWeight.SemiBold)
    Text("心诚则灵 · 随缘得签",color=muted,fontSize=12.sp)
    Box(Modifier.fillMaxWidth().weight(1f),contentAlignment=Alignment.Center){
     StickScene(shaking)
     if(draw>0) Column(Modifier.padding(horizontal=34.dp).background(Brush.verticalGradient(listOf(Color(0xFFF5E5BE),Color(0xFFD8B77D))),RoundedCornerShape(8.dp)).padding(20.dp),horizontalAlignment=Alignment.CenterHorizontally){
      Text("第"+listOf(18,27,6,42,13)[(draw-1)%5]+"签",color=Color(0xFF5B2819),fontSize=22.sp,fontWeight=FontWeight.Bold)
      Text(listOf("上上签","中吉签","上吉签","中平签","上上签")[(draw-1)%5],color=Color(0xFF9A4A25),fontSize=14.sp)
      Spacer(Modifier.height(10.dp))
      Text(listOf("云开月明，所求渐成。","守得云开，静待花开。","春风入户，万事渐兴。","行稳致远，勿急勿躁。","心灯不灭，前路自明。")[(draw-1)%5],color=Color(0xFF4A281B),fontSize=17.sp,fontWeight=FontWeight.SemiBold)
      Spacer(Modifier.height(8.dp));Text("凡事以诚为本，顺势而行。此签仅作传统文化体验与自我观照。",color=Color(0xFF684B35),fontSize=11.sp,lineHeight=18.sp)
     }
    }
    GoldButton(if(shaking)"签筒摇动中…" else if(draw>0)"再求一签" else "摇签求签"){if(!shaking){shaking=true;draw=0}}
    Spacer(Modifier.height(9.dp));GoldButton(if(draw>0)"收起签文" else "返回上香"){if(draw>0)draw=0 else page=0}
   }
   Spacer(Modifier.height(14.dp));Text("传统文化体验 · 不作现实决策依据",color=Color(0xFF80664F),fontSize=10.sp);Spacer(Modifier.height(14.dp))
  }
 }
 LaunchedEffect(shaking){if(shaking){delay(1700);shaking=false;draw=Random.nextInt(1,6)}}
}
@Composable private fun Pill(s:String,on:Boolean,click:()->Unit){Box(Modifier.background(if(on)Color(0xFF713522)else Color(0x332D1A14),RoundedCornerShape(22.dp)).clickable{click()}.padding(horizontal=22.dp,vertical=9.dp)){Text(s,color=if(on)gold else muted,fontSize=13.sp)}}
@Composable fun IncenseScene(lit:Boolean){
 val tr= rememberInfiniteTransition(label="smoke");val p by tr.animateFloat(0f,1f,infiniteRepeatable(tween(3600,easing=LinearEasing)),label="p")
 Box(Modifier.fillMaxWidth().height(330.dp),contentAlignment=Alignment.Center){
  Canvas(Modifier.fillMaxSize()){
   val w=size.width;val h=size.height
   drawRect(Brush.verticalGradient(listOf(Color(0xFF2C130F),Color(0xFF140C0A))))
   drawCircle(Color(0x33E7A64D),w*.38f,Offset(w*.5f,h*.38f))
   drawRoundRect(Color(0xFF572016),Offset(w*.04f,h*.08f),Size(w*.14f,h*.67f),androidx.compose.ui.geometry.CornerRadius(12f))
   drawRoundRect(Color(0xFF572016),Offset(w*.82f,h*.08f),Size(w*.14f,h*.67f),androidx.compose.ui.geometry.CornerRadius(12f))
   for(x in listOf(w*.10f,w*.90f)){drawLine(Color(0xFFB77C3C),Offset(x,h*.12f),Offset(x,h*.60f),3f);drawCircle(Color(0xFFFFB85A),9f,Offset(x,h*.19f))}
   drawRoundRect(Color(0xFF4A2118),Offset(w*.09f,h*.69f),Size(w*.82f,h*.17f),androidx.compose.ui.geometry.CornerRadius(14f))
   drawRoundRect(Color(0xFFC18A4B),Offset(w*.09f,h*.69f),Size(w*.82f,h*.025f),androidx.compose.ui.geometry.CornerRadius(8f))
   drawOval(Color(0xFFB47A3D),Offset(w*.27f,h*.58f),Size(w*.46f,h*.16f))
   drawRoundRect(Brush.verticalGradient(listOf(Color(0xFFC28C4B),Color(0xFF69401F))),Offset(w*.30f,h*.58f),Size(w*.40f,h*.13f),androidx.compose.ui.geometry.CornerRadius(22f))
   drawOval(Color(0xFF321A12),Offset(w*.31f,h*.57f),Size(w*.38f,h*.045f))
   for(i in 0..2){val x=w*(.43f+i*.07f);drawLine(Color(0xFFD4A46A),Offset(x,h*.29f),Offset(x,h*.59f),5f);if(lit){drawCircle(Color(0xFFFF8C32),7f,Offset(x,h*.285f));for(j in 0..4){val t=(p+j*.19f)%1f;val y=h*(.28f-t*.22f);val sway=sin((p*5.5f+j*1.7f).toDouble()).toFloat()*w*.018f;drawCircle(Color.White.copy(alpha=(1-t)*.15f),w*(.012f+t*.012f),Offset(x+sway,y))}}}
   drawLine(Color(0x557F482C),Offset(w*.08f,h*.88f),Offset(w*.92f,h*.88f),2f)
  }
  if(!lit)Text("三炷清香 · 静候点燃",color=Color(0xFFE0C18C),fontSize=12.sp)
 }
}
@Composable private fun StickScene(shaking:Boolean){
 val tr= rememberInfiniteTransition(label="sticks");val p by tr.animateFloat(0f,1f,infiniteRepeatable(tween(600,easing=LinearEasing)),label="p")
 Canvas(Modifier.fillMaxWidth().height(330.dp)){
  val w=size.width;val h=size.height
  drawCircle(Color(0x22D7A45C),w*.38f,Offset(w*.5f,h*.48f))
  drawRoundRect(Brush.verticalGradient(listOf(Color(0xFF9A4A27),Color(0xFF4A1A13))),Offset(w*.24f,h*.30f),Size(w*.52f,h*.52f),androidx.compose.ui.geometry.CornerRadius(36f))
  drawRoundRect(Color(0xFFD5A65C),Offset(w*.23f,h*.28f),Size(w*.54f,h*.075f),androidx.compose.ui.geometry.CornerRadius(18f))
  drawOval(Color(0xFF2A100D),Offset(w*.25f,h*.26f),Size(w*.50f,h*.10f))
  for(i in 0..8){val x=w*(.31f+i*.047f);val sway=if(shaking)sin((p*6+i).toDouble()).toFloat()*14f else 0f;drawLine(Color(0xFFE9D7AD),Offset(x+sway,h*.09f),Offset(x+sway,h*.57f),5f)}
  drawRoundRect(Color(0xFFD7AE68),Offset(w*.32f,h*.78f),Size(w*.36f,h*.045f),androidx.compose.ui.geometry.CornerRadius(10f))
 }
}
@Composable fun GoldButton(s:String,click:()->Unit){Box(Modifier.fillMaxWidth().height(49.dp).background(Brush.horizontalGradient(listOf(Color(0xFF8A4D29),Color(0xFFE0BD78),Color(0xFF8A4D29))),RoundedCornerShape(25.dp)).clickable{click()},contentAlignment=Alignment.Center){Text(s,color=Color(0xFF2A120D),fontSize=15.sp,fontWeight=FontWeight.Bold,letterSpacing=2.sp)}}
