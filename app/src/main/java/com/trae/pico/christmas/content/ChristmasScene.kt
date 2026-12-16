package com.trae.pico.christmas.content

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.util.Log
import com.pico.spatial.core.container.SpatialViewContent
import com.pico.spatial.core.ecs.*
import com.pico.spatial.core.ecs.resource.*
import com.pico.spatial.core.math.*
import com.pico.spatial.tracking.hand.*
import com.pico.spatial.tracking.hmd.*
import kotlinx.coroutines.yield
import kotlin.math.*

private const val TAG = "Northlight"
// Only the debug source set declares a receiver. Consume events on the scene thread.
internal val previewEvents=java.util.concurrent.ConcurrentLinkedQueue<Int>()

/**
 * PICO 真机快速调试配置区（《鲸夜平安》25s 封版参数）
 * 周五上真机微调时只需修改此处常量：
 */
private object PeaceConfig {
    // 1. 整体场景距离与高度偏移（相对初始基准位置，正Z朝向玩家、负Z远离玩家；正Y向上）
    const val SCENE_DISTANCE_OFFSET = 0f
    const val SCENE_HEIGHT_OFFSET = 0f

    // 星鲸整体相对轨道的抬升高度（确保大胸鳍/腹部与下方轨道留出清晰悬浮空隙）
    const val WHALE_ELEVATION_OFFSET = 0.34f

    // 2. 各交互点裸手触发半径（米，已预留 0.18m~0.22m 舒适容错）
    const val HOUSE_TOUCH_RADIUS = 0.19f
    const val TRAIN_TOUCH_RADIUS = 0.21f
    const val WHALE_TOUCH_RADIUS = 0.22f
    const val STARDUST_ORB_TOUCH_RADIUS = 0.20f

    // 3. 星尘光团与烫金祝福文字停驻位置（相对玩家镜头 eye）
    const val STARDUST_ORB_REST_DISTANCE = 0.58f
    const val STARDUST_ORB_REST_HEIGHT = -0.04f
    const val WISH_TEXT_DISTANCE = 0.82f
    const val WISH_TEXT_HEIGHT = 0.11f

    // 4. 全屋粒子发射范围（约 4m × 3m × 4m，以玩家镜头 eye 为中心）
    const val SNOW_FIELD_WIDTH = 4.0f
    const val SNOW_FIELD_HEIGHT = 3.0f
    const val SNOW_FIELD_DEPTH = 4.0f

    // 5. 极光与雪橇平滑淡入时长（秒）
    const val AURORA_FADE_IN_SEC = 1.5f
    const val SLEIGH_FADE_IN_SEC = 1.5f
}
private const val GRAB_FACTOR=1.5f
private const val RING_SCALE=.027f
private const val STAR_SCALE=.047f
private const val RING_RADIUS=RING_SCALE*1.65f*GRAB_FACTOR
private const val STAR_RADIUS=STAR_SCALE*.55f*GRAB_FACTOR
private const val LIFT=.02f
private const val FLIGHT=.66f
private const val BAND_SIZE=26
private const val TRAIL_SIZE=80
private const val ROUND = 45f
private const val TAU = 6.2831853f
private fun ease(x:Float):Float {
    val t=x.coerceIn(0f,1f)
    return t*t*(3-2*t)
}
private fun elasticOut(x:Float):Float {
    val u=x.coerceIn(0f,1f)
    if(u<=0f || u>=1f) return u
    return 2f.pow(-10f*u)*sin((u*10f-.75f)*(TAU/3f))+1f
}
private fun Entity.pose(p:Vector3, scale:Float=1f, yaw:Float=0f, tilt:Float=0f, pitch:Float=0f) {
    components[TransformComponent::class.java]?.apply {
        setPosition(p)
        setScaleVector(Vector3(scale,scale,scale))
        setEulerAngles(EulerAngles(pitch,yaw,tilt))
    }
}
private fun Entity.hide() = pose(Vector3(0f,-10f,0f),.001f)
private val fingertips=intArrayOf(5,10,15,20,25)
private class Catcher(val star:Entity,val tips:List<Entity>,val halos:List<Entity>,
                      val trail:List<Entity>,val sparks:List<Entity>) {
    private val samples=Array(trail.size){Vector3.ZERO}
    private var sampled=-1f
    fun clearHand(){
        tips.forEach { it.hide() }
        halos.forEach { it.hide() }
        trail.forEach { it.hide() }
        sampled=-1f
    }
    fun lightHand(pose:HandPose?,t:Float,yaw:Float){
        val joints=pose?.handJoints
        val index=joints?.getOrNull(10)?.position
        if(index==null){clearHand();return}
        tips.forEachIndexed { i,tip ->
            val p=joints.getOrNull(fingertips[i])?.position
            if(p==null){
                tip.hide()
                halos.getOrNull(i)?.hide()
            }else{
                tip.pose(p,if(i<2) .74f else .37f)
                halos.getOrNull(i)?.components?.get(TransformComponent::class.java)?.apply {
                    setPosition(p)
                    val r=if(held) .021f else .014f
                    setScaleVector(Vector3(r,r,r))
                    setEulerAngles(EulerAngles(90f,yaw,0f))
                }
            }
        }
        // Sample by time so the trail length is independent of display refresh rate.
        if(sampled<0 || t-sampled>.15f || Vector3.distance(index,samples[0])>.14f){
            samples.fill(index)
            sampled=t
        }else if(t-sampled>=.032f){
            for(i in samples.lastIndex downTo 1)samples[i]=samples[i-1]
            samples[0]=index
            sampled=t
        }
        trail.forEachIndexed { i,spark ->
            val p=samples[i]
            if(Vector3.distance(p,index)<.007f)spark.hide()
            else spark.pose(p+Vector3.UP*(.002f*sin(13*t+i*2f)),.43f*(1f-i.toFloat()/trail.size))
        }
    }
    var closed=false
    var held=false
    var grab=Vector3.ZERO
    var last=Vector3.ZERO
    var lastSeen=-10f
    var launch=-10f
    var from=Vector3.ZERO
    var peakLift=0f
    var dual=false
    var perfect=false
    var prev=Vector3.ZERO
    var prevT=-10f
    var sweepT=-10f
    var flying=false
}
private class Quest(val name:String,val kind:Int,val goal:Int,val reward:Int)
private val quests=listOf(
    Quest("连投3次",0,3,300),Quest("神投2次",1,2,400),Quest("双星连击",2,1,500),
    Quest("连击×5",3,5,800),Quest("投喂12次",0,12,1000))
private const val COMBO_WINDOW=3.4f
private const val COMBO_MAX=10
private const val SAMPLE_RATE=22050
private fun synth(freqs:List<Float>):ShortArray {
    val n=(SAMPLE_RATE*.6f).toInt()
    return ShortArray(n){ i ->
        val s=i/SAMPLE_RATE.toFloat()
        var v=0f
        for(f in freqs)v+=sin(TAU*f*s)+.4f*sin(TAU*2f*f*s)+.15f*sin(TAU*3.01f*f*s)
        v*=exp(-5.2f*s)*min(1f,s*500f)*.42f/freqs.size
        (v*32767f).toInt().coerceIn(-32767,32767).toShort()
    }
}
class ChristmasScene(private val context:android.content.Context) {
    private lateinit var aurora:List<Entity>
    private lateinit var treeLights:List<Entity>
    private lateinit var treeStar:Entity
    private lateinit var treeCrown:Entity
    private lateinit var chimney:List<Entity>
    private lateinit var steam:List<Entity>
    private lateinit var bonusStar:Entity
    private lateinit var bonusPins:List<Entity>
    private lateinit var bloom:Entity
    private var trainAngle=-2.5f
    private var lastToyT=0f
    private var whistle: android.media.MediaPlayer? = null
    private var bonusOn=false
    private var bonusFlying=false
    private var bonusAt=-20f
    private var bonusPos=Vector3.ZERO
    private var bonusFrom=Vector3.ZERO
    private var bonusLaunch=-20f
    private var bonusN=0
    private lateinit var meteors:List<Entity>
    private lateinit var flakes:List<Entity>
    private lateinit var flightTrail:List<List<Entity>>
    private var auroraUntil=-20f
    private var stormUntil=-20f
    private lateinit var confetti:List<Entity>
    private lateinit var shock:Entity
    private var questIdx=0
    private var questProg=0
    private var questDone=-20f
    private var questText=""
    private var questTotal=0
    private var strength=1f
    private val chimes=ArrayList<ShortArray>()
    private val live=ArrayList<Pair<android.media.AudioTrack,Float>>()
    private val vib by lazy { context.getSystemService(android.os.Vibrator::class.java) }
    private fun haptic(ms:Long,amp:Int){
        runCatching { vib?.vibrate(android.os.VibrationEffect.createOneShot(ms,amp.coerceIn(1,255))) }
    }
    private fun sfx(i:Int,t:Float){
        runCatching {
            live.removeAll { if(t-it.second>1.2f || live.size>6){it.first.release();true} else false }
            val d=chimes[i.coerceIn(0,chimes.lastIndex)]
            val track=android.media.AudioTrack.Builder()
                .setAudioAttributes(android.media.AudioAttributes.Builder()
                    .setUsage(android.media.AudioAttributes.USAGE_GAME)
                    .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
                .setAudioFormat(android.media.AudioFormat.Builder()
                    .setEncoding(android.media.AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(SAMPLE_RATE)
                    .setChannelMask(android.media.AudioFormat.CHANNEL_OUT_MONO).build())
                .setBufferSizeInBytes(d.size*2)
                .setTransferMode(android.media.AudioTrack.MODE_STATIC).build()
            track.write(d,0,d.size)
            track.play()
            live.add(track to t)
        }
    }
    private fun advanceQuest(t:Float,dual:Boolean,perfect:Boolean){
        val q=quests[questIdx%quests.size]
        when(q.kind){
            0 -> questProg++
            1 -> if(perfect)questProg++
            2 -> if(dual)questProg++
            else -> questProg=max(questProg,combo)
        }
        if(questProg>=q.goal){
            val reward=q.reward*(1+questIdx/quests.size)
            score+=reward
            questTotal++
            questDone=t
            questText="愿望达成  ${q.name}  +$reward"
            questIdx++
            questProg=0
            strength+=1.3f
            sfx(chimes.lastIndex,t)
            haptic(160,255)
            Log.i(TAG,questText)
        }
    }
    private lateinit var heroGift:Entity
    private lateinit var giftLidL:Entity
    private lateinit var giftLidR:Entity
    private lateinit var starMist:List<Entity>
    private lateinit var wingL:Entity
    private lateinit var wingR:Entity
    private lateinit var houseDoor:Entity
    private lateinit var houseInterior:Entity
    private lateinit var hearthLight:Entity
    private lateinit var deerHead:Entity
    private lateinit var sofaShadowCatcher:Entity
    private lateinit var causticsDecal:Pair<Entity,UnlitMaterial>
    private lateinit var bokehOrbs:List<Entity>
    private lateinit var blowholePillar:List<Entity>
    private lateinit var orbGlows:List<Pair<Entity,UnlitMaterial>>
    private var doorOpen=0f
    private var twoHandPinchDist=-1f
    private var twoHandStartScale=1f
    private var treeSpringYaw=0f
    private var treeSpringVel=0f
    private var prevWhaleX=0f
    private var nuzzleOffset=Vector3.ZERO
    private var nuzzleHeading=0f
    private var nuzzleLastHand:Vector3?=null
    private lateinit var seam:List<Entity>
    private lateinit var edgeLight:UnlitMaterial
    private lateinit var edges:List<Entity>
    private var previewHit=-20f
    private lateinit var highlights:List<Entity>
    private lateinit var cabinGlow:Entity
    private var previewPull=-1f
    private var pull=0f
    private var twinHit=-20f
    private var previewRound=false
    private lateinit var rimLight:Entity
    private var rimOn=false
    private lateinit var robot:Entity
    private lateinit var giftDust:Entity
    private lateinit var giftFlash:Entity
    private lateinit var shadow:Entity
    private lateinit var carriageShadow:Entity
    private lateinit var cabinShadow:Entity
    private lateinit var pineShadow:Entity
    private lateinit var deerShadow:Entity
    private lateinit var whaleMist:List<Entity>
    private lateinit var whaleRipple:Pair<Entity,UnlitMaterial>
    private lateinit var wishSign:Entity
    private var islandUserYaw=0f
    private var islandUserScale=1f
    private var grabHandIdx=-1
    private var grabStartHand=Vector3.ZERO
    private var grabStartYaw=0f
    private var grabStartScale=1f
    private var treeWaveTime=-10f
    private var treeWaveSpeed=0f
    private val prevWaveHands=arrayOfNulls<Vector3>(2)
    private lateinit var keyLight:Entity
    private lateinit var pool:Entity
    private lateinit var lamp:Entity
    private lateinit var robotHalo:Entity
    private var swimController:com.pico.spatial.core.ecs.animation.AnimationPlaybackController?=null
    // Spherical particles need no rotation or repeated writes while hidden.
    private val parked=java.util.Collections.newSetFromMap(java.util.IdentityHashMap<Entity,Boolean>())
    private fun Entity.park(){
        if(parked.add(this))hide()
    }
    private fun Entity.particle(p:Vector3,size:Float){
        parked.remove(this)
        components[TransformComponent::class.java]?.apply {
            setPosition(p)
            setScaleVector(Vector3(size,size,size))
        }
    }
    private var roundTicks=0
    private var lastCheck=-10f
    private lateinit var train:Entity
    private lateinit var rail:Entity
    private var ready=false
    private val starts=arrayOfNulls<Vector3>(2)
    private val dots=mutableListOf<Entity>()
    private val teach=mutableListOf<Entity>()
    private var focus=-1f
    private var opened=-1f
    private val unlock=FloatArray(6){-1f}
    private fun growth(i:Int,t:Float)=if(unlock[i]<0f)0f else ease((t-unlock[i])/.74f)
    private fun toys(t:Float,home:Vector3,age:Float) {
        val a=baseYaw
        val deg=a*57.29578f
        if(shortTake){
            rail.hide();train.hide();pool.hide();carriageShadow.hide();lamp.hide();robot.hide();robotHalo.hide()
            if(age<.78f){
                shadow.pose(home+offset(0f,-.26f+PeaceConfig.SCENE_HEIGHT_OFFSET,-.67f+PeaceConfig.SCENE_DISTANCE_OFFSET,a),.32f,deg)
            }else shadow.hide()
            if(age in 0f..1.45f){
                val mu=age/1.45f
                val mfade=ease(age/.25f)*(1f-ease((age-.75f)/.70f))
                val boxCenter=home+offset(0f,-.08f+PeaceConfig.SCENE_HEIGHT_OFFSET,-.67f+PeaceConfig.SCENE_DISTANCE_OFFSET,a)
                val vdir=(eye-boxCenter).normalize()
                val vang=atan2(vdir.x,vdir.z)*57.29578f
                val vpitch=-asin(vdir.y.coerceIn(-1f,1f))*57.29578f
                starMist.forEachIndexed { idx,m ->
                    val ang=idx*2.39996f+age*1.4f
                    val rad=(.05f+.28f*mu)*(.75f+.25f*(idx%3))
                    val mp=boxCenter+offset(rad*cos(ang),.08f+.42f*mu+.04f*sin(idx*3f),.35f*rad*sin(ang),a)
                    m.pose(mp,max(.001f,(.05f+.09f*mu)*mfade),vang,pitch=vpitch)
                }
            }else starMist.forEach { it.hide() }
        }else{
            starMist.forEach { it.hide() }
        val base=home+offset(0f,-.716f,-2.14f,a)
        val track=growth(3,t)
        val theta=run {
            val dt=(t-lastToyT).coerceIn(0f,.1f)
            lastToyT=t
            if(unlock[3]<0f){trainAngle=-2.5f;0f} else {trainAngle+=dt*(if(feeds>=9)2.4f else 1.24f);trainAngle}
        }
        rail.pose(base,max(.001f,track),deg)
        train.pose(base+offset(.89f*sin(theta)*track,.012f,.89f*cos(theta)*track,a),max(.001f,.228f*track),deg+theta*57.29578f)
        pool.pose(base+Vector3.UP*(-.028f),max(.001f,1.25f*track),deg)
        val spot=base+offset(.89f*sin(theta)*track,-.013f,.89f*cos(theta)*track,a)
        carriageShadow.pose(spot,max(.001f,.29f*track),deg)
        lamp.pose(spot+offset(.204f*track*cos(theta),.011f,-.204f*track*sin(theta),a),max(.001f,.213f*track),deg)
        steam.forEachIndexed { j,e ->
            if(feeds<9 || track<=0f){e.hide();return@forEachIndexed}
            val u=(t*2.35f+j.toFloat()/steam.size)%1f
            val th=theta-1.02f*u
            val stack=base+offset(.89f*sin(th)+.075f*cos(th),.23f+.21f*u,
                .89f*cos(th)-.075f*sin(th),a)
            e.pose(stack,(.056f+.095f*u)*(1f-ease((u-.55f)/.45f)),deg,35f*u,pitch=90f)
        }
        val ageBot=if(unlock[4]<0f)-1f else t-unlock[4]
        if(ageBot<0f){
            robot.hide();robotHalo.hide();shadow.hide()
        } else {
            // Keep the whole toy outside the 0.89 m rail, below the return flight.
            val dock=base+offset(-.713f,-.065f,.79f,a)
            val u=(ageBot/.6f).coerceIn(0f,1f)-1f
            val pop=1f+2.7f*u*u*u+1.7f*u*u
            robot.pose(dock,max(.001f,.30f*pop),deg+29f+3f*sin(t*2f))
            shadow.pose(dock-Vector3.UP*.003f,max(.001f,.18f*pop),deg)
            val pulse=ease(ageBot/.29f)*(1f-ease((ageBot-.52f)/.55f))
            if(pulse<=0f)robotHalo.hide()
            else robotHalo.pose(dock+offset(-.056f,.103f,-.111f,a),.30f*pulse,deg+33f,pitch=68f)
        }
        }
        // A brief amber core followed by a slower expanding field of warm sparks.
        if(age in .23f..1.95f){
            val bloom=ease((age-.23f)/.29f)*(1-ease((age-.52f)/.52f))
            val flare=ease((age-.23f)/.55f)*(1-ease((age-.81f)/1.14f))
            giftFlash.pose(home+offset(0f,0f,-.52f,a),.001f+.31f*bloom,deg,pitch=90f)
            giftDust.pose(home+offset(0f,.045f*flare,-.59f,a),.001f+.39f*flare,deg+age*17f)
        }else{
            giftFlash.hide()
            giftDust.hide()
        }
        // Keep the ribbon and clasp attached. Collapse into the starburst before the whale rises.
        val boxLimit=if(shortTake) 1.45f else .78f
        val visible=age<boxLimit
        if(visible!=rimOn){
            rimOn=visible
            rimLight.components.set(DirectionalLightComponent(Color4(1f,.49f,.16f,1f),if(visible) 185f else 0f,false))
        }
        if(visible){
            rimLight.pose(home)
            rimLight.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(-22f,deg+143f,0f))
            val burst=ease(age/.32f)
            val fade=ease((age-(boxLimit-.50f))/.50f)
            val tension=if(age<0f)pull else 1f-fade
            val openLift=if(shortTake) max(pull*.45f,burst) else 0f
            val shake=.0028f*tension
            val ribbonBob=if(shortTake && age<0f) .015f*sin(TAU*t/2.8f) else .015f*sin(TAU*t/3.5f)
            val p=home+offset(shake*sin(t*72),ribbonBob+.035f*burst+.045f*openLift+shake*cos(t*83),-.67f,a)
            val size=max(.001f,.148f*(1+.12f*burst)*(1-fade))
            heroGift.pose(p,size,deg-25f+5f*sin(TAU*t/14f),pitch=10f-42f*openLift)
            if(shortTake){
                val popLid=ease(age/.28f)
                val lidFade=1f-fade
                giftLidL.pose(p+offset(-.05f-.18f*popLid,.095f+.09f*popLid,-.02f,a),max(.001f,size*1.05f*lidFade),deg-25f,tilt=72f*popLid)
                giftLidR.pose(p+offset(.05f+.18f*popLid,.095f+.09f*popLid,-.02f,a),max(.001f,size*1.05f*lidFade),deg-25f,tilt=-72f*popLid)
            }else{giftLidL.hide();giftLidR.hide()}
            // Warm-gold breathing pulse on the gift ribbon bow to invite opening without text prompts.
            val breathGlow=if(shortTake && age<0f) .45f+.55f*(.5f+.5f*sin(t*2.6f)) else tension
            if(breathGlow>0f)edgeLight.setBaseColor(Color4(.38f+.62f*breathGlow,.12f+.67f*breathGlow,.025f+.26f*breathGlow,1f))
            edges.forEachIndexed { i,e ->
                if(breathGlow<=0f)e.hide()
                else e.pose(if(i==2)Vector3(.713f,.006f,0f) else Vector3(if(i==0)-.416f else .416f,.006f,.723f))
            }
            seam.forEachIndexed { i,glow ->
                if(breathGlow<=0f)glow.hide() else {
                    glow.pose(if(i==0)Vector3(0f,.006f,.745f) else Vector3(.725f,.006f,0f),
                        yaw=90f*i,pitch=90f)
                    glow.components[TransformComponent::class.java]?.setScaleVector(
                        Vector3(.69f+.13f*breathGlow,1f,.024f+.30f*breathGlow))
                }
            }
        } else { heroGift.hide(); giftLidL.hide(); giftLidR.hide() }
    }
    private val hands=HandTrackingProvider()
    private val head=HMDTrackingProvider()
    private val roots=mutableListOf<Entity>()
    private val players=mutableListOf<Catcher>()
    private lateinit var snow:Entity
    private lateinit var snowDust:List<Entity>
    private lateinit var sledTrail:List<Entity>
    private lateinit var dial:Entity
    private lateinit var plume:Entity
    private lateinit var nova:Entity
    private lateinit var twinDust:Entity
    // HUD lower edge is at (0.66 - 0.099 * 0.72 / 2) / 1.176 = 0.531 of depth.
    // A unit-radius, camera-parallel burst keeps its entire footprint below 0.46.
    private fun dustRoom(p:Vector3):Float {
        val delta=p-eye
        val depth=Vector3.dot(delta,offset(0f,0f,-1f))
        return if(depth<.1f) 0f else .46f*depth-delta.y
    }
    private fun spray(node:Entity,pos:Vector3,age:Float,spin:Float) {
        val u=age/1.06f
        val radius=min(.267f*ease(u/.4f)*(1-ease((u-.4f)/.6f)),dustRoom(pos))
        if(u !in 0f..1f || radius<.002f)node.hide()
        else node.pose(pos,radius,yaw*57.29578f,spin*(.2f+u))
    }
    private val rings=mutableListOf<Entity>()
    private val dust=mutableListOf<Entity>()
    private lateinit var island:Entity
    private lateinit var deer:Entity
    private lateinit var tree:Entity
    private lateinit var house:Entity
    private lateinit var sled:Entity
    private lateinit var board:Entity
    private lateinit var ink:UnlitMaterial
    private var lastText=""
    private var active=false
    private var requested=false
    private var center:Vector3?=null
    private var eye=Vector3.ZERO
    private var yaw=0f
    private var baseYaw=0f
    private var target=Vector3.ZERO
    private var orbiting=false
    private var begin=-1f
    private var score=0
    private var combo=0
    private var best=0
    private var feeds=0
    private var hit=-20f
    private var burst=Vector3.ZERO
    private var text=""
    private var lastLap=-1
    private var ended=false
    private var sound:android.media.MediaPlayer?=null
    private val epoch=java.lang.System.nanoTime()
    private val now get()=(java.lang.System.nanoTime()-epoch)*1e-9f
    private fun track() {
        if(active)return
        val permission="com.picovr.permission.HAND_TRACKING"
        if(context.checkSelfPermission(permission)!=0) {
            if(!requested) {
                requested=true
                val owner=generateSequence(context) { (it as? android.content.ContextWrapper)?.baseContext }
                    .filterIsInstance<android.app.Activity>().firstOrNull()
                Log.i(TAG,"permission owner=$owner")
                owner?.requestPermissions(arrayOf(permission),74)
            }
            return
        }
        Log.i(TAG,"Hand tracking ${hands.start()}")
        active=true
    }
    private fun label(s:String) {
        if(s==lastText)return
        lastText=s
        val b=Bitmap.createBitmap(768,88,Bitmap.Config.ARGB_8888)
        val c=Canvas(b)
        c.drawColor(0xff091934.toInt())
        val border=Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color=0xffd9a764.toInt()
            style=Paint.Style.STROKE
            strokeWidth=2.5f
        }
        c.drawRoundRect(5f,5f,763f,83f,25f,25f,border)
        for(x in listOf(36f,732f)){
            c.save()
            c.rotate(45f,x,44f)
            c.drawRect(x-9,35f,x+9,53f,border)
            c.restore()
        }
        val p=Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color=0xffffdb86.toInt()
            textAlign=Paint.Align.CENTER
            textSize=42f
            isFakeBoldText=true
            textSize*=min(1f,625f/measureText(s))
        }
        c.drawText(s,384f,44f-(p.ascent()+p.descent())/2,p)
        ink.setBaseColorTexture(TextureResource.create(b))
    }
    suspend fun build(c:SpatialViewContent) {
        head.start()
        track()
        fun attach(e:Entity):Entity {
            e.hide()
            roots.add(e)
            c.addEntity(e)
            return e
        }
        fun mat(r:Float,g:Float,b:Float)=UnlitMaterial.create().apply { setBaseColor(Color4(r,g,b,1f)) }
        keyLight=attach(Entity().apply {
            components.set(DirectionalLightComponent(Color4(1f,.64f,.34f,1f),710f,true))
        })
        val reflections=attach(Entity())
        val giftReflections=attach(Entity())
        giftReflections.pose(Vector3.ZERO)
        reflections.pose(Vector3.ZERO)
        TextureResource.load("winter.ktx",LoadType.FROM_ASSETS).use { texture ->
            val source=ImageBasedLightSource.Single(texture)
            reflections.components.set(ImageBasedLightComponent(source,8.2f))
            giftReflections.components.set(ImageBasedLightComponent(source,7.4f))
            reflections.components.set(StageEnvironmentLightingComponent(source,4.2f))
        }
        fun shade(node:Entity,metal:Boolean,probe:Entity=reflections) {
            if(node.components[ModelComponent::class.java]!=null){
                node.components.set(DynamicShadowComponent(true,true,false))
                node.components.set(ImageBasedLightReceiverComponent(probe))
                node.components.set(EnvironmentLightingSettingsComponent(if(metal) .88f else .58f))
            }
            node.getChildren().forEach { shade(it,metal,probe) }
        }
        val metals=setOf("star","rail","clockwork","heroGift","peaceGiftLidL","peaceGiftLidR")
        val solids=metals+setOf("house","peaceHouse","peaceDoor","peaceInterior","tree","peaceTree","village","villageClear","peaceSnow","sled","deer","peaceDeer","peaceDeerBody","peaceDeerHead","train")
        suspend fun model(name:String):Entity {
            val e=Entity()
            e.addChild(context.assets.open("$name.glb").use { Entity.loadSuspend(it,ModelFormat.GLTF) })
            if(name in solids)shade(e,name in metals,if(name=="heroGift") giftReflections else reflections)
            yield()
            return e
        }
        ink=mat(1f,1f,1f)
        board=attach(ModelEntity(MeshResource.createBox(Vector3(.86f,.099f,.002f),.0009f),ink))
        dial=attach(model("orrery"))
        plume=attach(model("river"))
        nova=attach(model("stardust"))
        twinDust=attach(model("stardust"))
        island=Entity()
        val whale=Entity()
        val rig=context.assets.open("peaceWhale.glb").use { Entity.loadSuspend(it,ModelFormat.GLTF) }
        shade(rig,false)
        whale.addChild(rig)
        val wingMat=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
            val wbmp=context.assets.open("peaceWing.png").use { android.graphics.BitmapFactory.decodeStream(it) }
            setBaseColorTexture(TextureResource.create(wbmp))
            setDepthWrite(false)
        }
        fun applyMatRecursive(e:Entity, m:Material) {
            e.components[ModelComponent::class.java]?.let { mc ->
                for(idx in 0 until mc.materials.size) mc.materials[idx]=m
            }
            e.getChildren().forEach { applyMatRecursive(it, m) }
        }
        wingL=model("peaceWingL").also { applyMatRecursive(it, wingMat); whale.addChild(it); it.hide() }
        wingR=model("peaceWingR").also { applyMatRecursive(it, wingMat); whale.addChild(it); it.hide() }
        whale.pose(Vector3(0f,-.372f,0f),.51f)
        island.addChild(whale)
        snow=model("villageClear")
        island.addChild(snow)
        cabinShadow=model("contact")
        pineShadow=model("contact")
        deerShadow=model("contact")
        island.addChild(cabinShadow)
        island.addChild(pineShadow)
        island.addChild(deerShadow)
        tree=model("peaceTree")
        house=model("peaceHouse")
        houseDoor=model("peaceDoor").also { house.addChild(it) }
        houseInterior=model("peaceInterior").also { house.addChild(it) }
        hearthLight=Entity().apply {
            components.set(PointLightComponent(Color4(1f,.58f,.20f,1f), 2.8f, .55f))
            pose(Vector3(.03f,.14f,-.12f))
        }.also { house.addChild(it) }
        deer=model("peaceDeerBody")
        deerHead=model("peaceDeerHead").also { deer.addChild(it) }
        listOf(tree,house,deer).forEach { island.addChild(it) }
        val mistBmp=context.assets.open("peaceStarMist.png").use { android.graphics.BitmapFactory.decodeStream(it) }
        val mistMat=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
            setBaseColorTexture(TextureResource.create(mistBmp))
            setDepthWrite(false)
            setOpacity(.28f)
        }
        val mistQuad=MeshResource.createBox(Vector3(.30f,.30f,.001f),0f)
        whaleMist=List(18){ ModelEntity(mistQuad,mistMat).also { island.addChild(it); it.hide() } }
        starMist=List(24){ attach(ModelEntity(mistQuad,mistMat)) }
        wishSign=model("peaceSign").also { island.addChild(it); it.hide() }
        attach(island)
        sled=attach(model("sled"))
        heroGift=attach(model("heroGift"))
        giftLidL=attach(model("peaceGiftLidL"))
        giftLidR=attach(model("peaceGiftLidR"))
        sofaShadowCatcher=attach(ModelEntity(MeshResource.createBox(Vector3(3.4f,.002f,2.2f),0f), UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
            setBaseColor(Color4(0f,0f,0f,0f))
            setDepthWrite(false)
        }).apply {
            components.set(GroundShadowComponent(false, true, true))
        })
        skies=List(9){attach(model("sky$it"))}
        drops=List(8){attach(model("playStar"))}
        prism=attach(model("prismOrb"))
        leadDeer=attach(model("deer"))
        crystals=List(16){attach(model("crystal"))}
        orb=attach(model("peaceCore"))
        warmSnow=model("peaceSnow").also { island.addChild(it); it.hide() }
        val decalMesh=MeshResource.createBox(Vector3(2f,2f,.001f),0f)
        fun decal(asset:String):Pair<Entity,UnlitMaterial> {
            val bitmap=context.assets.open(asset).use { android.graphics.BitmapFactory.decodeStream(it) }
            val material=UnlitMaterial.create(BlendingMode.TRANSPARENT)
            material.setBaseColorTexture(TextureResource.create(bitmap))
            material.setDepthWrite(false)
            return attach(ModelEntity(decalMesh,material)) to material
        }
        contactRings=List(4){ decal("peaceRipple.png") }
        whaleRipple=decal("peaceRipple.png")
        causticsDecal=decal("peaceCaustics.png")
        val bokehBmp=context.assets.open("peaceBokeh.png").use { android.graphics.BitmapFactory.decodeStream(it) }
        val bokehMat=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
            setBaseColorTexture(TextureResource.create(bokehBmp))
            setDepthWrite(false)
        }
        val bokehMesh=MeshResource.createBox(Vector3(.085f,.085f,.001f),0f)
        bokehOrbs=List(18){ attach(ModelEntity(bokehMesh,bokehMat)) }
        val softGlowBmp=context.assets.open("peaceSoftGlow.png").use { android.graphics.BitmapFactory.decodeStream(it) }
        val softGlowMat=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
            setBaseColorTexture(TextureResource.create(softGlowBmp))
            setDepthWrite(false)
        }
        val softGlowMesh=MeshResource.createBox(Vector3(.026f,.026f,.001f),0f)
        blowholePillar=List(32){ attach(ModelEntity(softGlowMesh,softGlowMat)) }
        val orbGlowMesh=MeshResource.createBox(Vector3(.26f,.26f,.001f),0f)
        orbGlows=List(3){ idx ->
            val m=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
                setBaseColorTexture(TextureResource.create(softGlowBmp))
                setDepthWrite(false)
                setOpacity(if(idx==0) .82f else if(idx==1) .52f else .30f)
            }
            attach(ModelEntity(orbGlowMesh,m)) to m
        }
        shortWish=attach(model("verse8"))
        glyphPoints=context.assets.open("wishGlyphs.csv").bufferedReader().useLines { rows ->
            rows.map { row ->
                val (x,y)=row.split(',')
                Vector3(x.toFloat(),y.toFloat(),0f)
            }.toList()
        }
        fun collectMaterials(entity:Entity):List<Material> {
            val materials=entity.components[ModelComponent::class.java]?.materials
            return (if(materials==null) emptyList() else List(materials.size){materials[it]}) +
                entity.getChildren().flatMap(::collectMaterials)
        }
        val auroraBmp=context.assets.open("peaceAurora.png").use { android.graphics.BitmapFactory.decodeStream(it) }
        val auroraMat=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
            setBaseColorTexture(TextureResource.create(auroraBmp))
            setDepthWrite(false)
        }
        fun applyAuroraMat(entity:Entity) {
            entity.components[ModelComponent::class.java]?.let { mc ->
                val list=mc.materials
                for(i in 0 until list.size) list[i]=auroraMat
            }
            entity.getChildren().forEach(::applyAuroraMat)
        }
        applyAuroraMat(skies[5])
        skyMaterials=listOf(auroraMat)
        wishes=List(8){attach(model("verse$it"))}
        if(android.os.Build.SUPPORTED_ABIS.any{it=="x86_64"}){
            val holoHandMat=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
                setBaseColor(Color4(.78f,.92f,1f,.42f))
                setDepthWrite(false)
            }
            for(side in listOf("left","right"))for(action in listOf("Touch","Pinch"))
                proxies.add(attach(model(side+action).also { applyMatRecursive(it,holoHandMat) }))
        }
        for(id in listOf(com.trae.pico.christmas.R.raw.hearth,com.trae.pico.christmas.R.raw.carousel,
            com.trae.pico.christmas.R.raw.whalesong,com.trae.pico.christmas.R.raw.wishbell,com.trae.pico.christmas.R.raw.reply)){
            cues.add(android.media.MediaPlayer.create(context,id))
        }
        edgeLight=mat(1f,.58f,.12f)
        edges=List(3){ i ->
            val dims=if(i==2)Vector3(.008f,.014f,1.34f) else Vector3(.48f,.014f,.008f)
            ModelEntity(MeshResource.createBox(dims,.002f),edgeLight).also { heroGift.addChild(it) }
        }
        seam=List(2){ model("lamp").also { heroGift.addChild(it) } }
        highlights=List(2){ attach(model("lamp")) }
        cabinGlow=model("lamp").also { island.addChild(it) }
        rimLight=attach(Entity())
        rail=attach(model("rail"))
        robot=attach(model("clockwork"))
        pool=attach(model("pool"))
        shadow=attach(model("contact"))
        carriageShadow=attach(model("contact"))
        lamp=attach(model("lamp"))
        robotHalo=attach(model("robotHalo"))
        giftDust=attach(model("giftDust"))
        giftFlash=attach(model("lamp"))
        train=attach(model("train"))
        val pin=MeshResource.createSphere(.004f)
        // Distant light specks cover only a few pixels in the headset.
        val moteMesh=MeshResource.createBox(Vector3(.0065f,.0065f,.0065f),0f)
        val gold=mat(1f,.65f,.17f)
        val pearl=mat(.91f,.94f,1f)
        val ice=mat(.56f,.81f,1f)
        repeat(64){ dots.add(attach(ModelEntity(pin,if(it%3==0)pearl else gold))) }
        contactDust=List(4){ List(10){ attach(ModelEntity(pin,gold)) } }
        wishDust=List(glyphPoints.size){ attach(ModelEntity(softGlowMesh,softGlowMat)) }
        warmSteam=List(18){ attach(ModelEntity(pin,gold)) }
        teach.add(attach(model("teachL")))
        teach.add(attach(model("teachR")))
        val champagne=mat(1f,.84f,.51f)
        snowDust=List(26){i ->
            ModelEntity(pin,if(i%3==0)pearl else champagne).also { snow.addChild(it) }
        }
        sledTrail=List(22){i -> attach(ModelEntity(pin,if(i%5==0)champagne else gold)) }
        repeat(2){
            rings.add(attach(model("nimbus")))
            val star=attach(model("star"))
            players.add(Catcher(star,
                List(5){attach(ModelEntity(pin,champagne))},
                List(2){attach(model("lamp"))},
                List(7){attach(ModelEntity(pin,if(it%3==0)champagne else gold))},
                List(4){attach(ModelEntity(pin,gold))}))
        }
        val lights=ArrayList<Entity>()
        repeat(28) { i ->
            val u=i/28f
            val r=.42f*(1-u)+.05f
            val light=ModelEntity(pin,pearl)
            light.pose(Vector3(r*cos(25*u),.12f+.8f*u,r*sin(25*u)),3.5f)
            tree.addChild(light);lights.add(light)
        }
        val softSnowBmp=context.assets.open("peaceSoftSnow.png").use { android.graphics.BitmapFactory.decodeStream(it) }
        val softSnowMat=UnlitMaterial.create(BlendingMode.TRANSPARENT).apply {
            setBaseColorTexture(TextureResource.create(softSnowBmp))
            setDepthWrite(false)
        }
        val softSnowMesh=MeshResource.createBox(Vector3(.028f,.028f,.001f),0f)
        repeat(TRAIL_SIZE+36) {
            dust.add(attach(ModelEntity(if(it%16==0) softSnowMesh else softGlowMesh, if(it%16==0) softSnowMat else softGlowMat)))
            if(it%20==0)yield()
        }
        val rose=mat(1f,.38f,.5f)
        val mint=mat(.45f,1f,.75f)
        val palette=listOf(gold,pearl,ice,rose,mint,champagne)
        confetti=List(56){ attach(ModelEntity(pin,palette[it%palette.size])) }
        shock=attach(model("nimbus"))
        val teal=mat(.2f,1f,.82f)
        val green=mat(.5f,1f,.42f)
        val violet=mat(.72f,.46f,1f)
        aurora=List(3*BAND_SIZE){ attach(ModelEntity(pin,when(it/BAND_SIZE){0->teal;1->green;else->violet})) }
        meteors=List(42){ attach(ModelEntity(pin,if(it%3==0)gold else champagne)) }
        flakes=List(42){ attach(ModelEntity(softSnowMesh,softSnowMat)) }
        flightTrail=List(2){ List(10){ attach(ModelEntity(pin,gold)) } }
        treeLights=lights
        treeCrown=model("star").also { island.addChild(it) }
        treeStar=model("lamp").also { island.addChild(it) }
        chimney=List(6){ model("vapor").also { island.addChild(it) } }
        steam=List(12){ attach(model("vapor")) }
        bonusStar=attach(model("star"))
        bonusPins=List(14){ attach(ModelEntity(pin,if(it%2==0)teal else mint)) }
        bloom=attach(model("lamp"))
        whistle=android.media.MediaPlayer.create(context,com.trae.pico.christmas.R.raw.train_whistle)?.apply {
            setOnCompletionListener { Log.i(TAG,"Train whistle completed") }
        }
        val notes=listOf(523.25f,587.33f,659.25f,783.99f,880f,1046.5f,1174.7f,1318.5f,1568f,1760f)
        notes.forEach { chimes.add(synth(listOf(it))) }
        chimes.add(synth(listOf(523.25f,659.25f,783.99f,1046.5f,1318.5f)))
        best=context.getSharedPreferences("whale",0).getInt("best",0)
        val clips=rig.getAnimationResources()
        Log.i(TAG,"Whale clips="+clips.size)
        // PICO advances the skinned clip independently of the island transform.
        val stroke=clips.firstOrNull { it.getName()=="Swim" } ?: clips.singleOrNull()
        if(stroke!=null) swimController=rig.playAnimation(stroke.repeat(9999))
        else Log.e(TAG,"Missing Swim clip in leviathan.glb")
        Log.i(TAG,"Ready hand hunt")
    }
    private fun offset(x:Float,y:Float,z:Float,a:Float=yaw)=
        Vector3(x*cos(a)+z*sin(a),y,z*cos(a)-x*sin(a))
    private fun saddleY(x:Float,z:Float)=0.032f-0.285f*x-0.12f*x*x-0.68f*z*z
    private fun Entity.billboard(p:Vector3,size:Float){
        parked.remove(this)
        val view=(eye-p)
        val dist=view.length().coerceAtLeast(.001f)
        val vn=view*(1f/dist)
        val ang=atan2(vn.x,vn.z)*57.29578f
        val pt=-asin(vn.y.coerceIn(-1f,1f))*57.29578f
        pose(p,size,ang,pitch=pt)
    }
    private fun award(t:Float,dual:Boolean,perfect:Boolean,sweep:Boolean=false) {
        combo=if(t-hit<COMBO_WINDOW) min(COMBO_MAX,combo+1) else 1
        val points=(if(sweep)60*combo else 100*combo+(if(perfect) 150 else 0)+(if(dual) 200 else 0))
        score+=points
        feeds++
        if(feeds==9){
            whistle?.start()
            Log.i(TAG,"Train boost feeds=9 whistle=${whistle?.isPlaying}")
        }
        if(feeds<=5 && unlock[feeds]<0f)unlock[feeds]=t
        burst=target
        if(dual)twinHit=t
        val tag=when(combo){3->" 星光涌动";5->" 极光爆发";8->" 流星暴雨";10->" 满星狂欢";else->""}
        text=(if(sweep)"星河挥洒" else if(dual)"双星连击" else if(perfect)"神投" else "投喂")+"  ×$combo   +$points"+tag
        if(combo>=5)auroraUntil=t+7f
        if(combo>=8)stormUntil=t+6f
        strength=1f+.12f*combo+(if(perfect).3f else 0f)+(if(dual).4f else 0f)
        sfx(combo-1,t)
        if(dual)sfx(min(COMBO_MAX-1,combo+2),t)
        haptic((40+combo*8L),90+combo*16)
        hit=t
        advanceQuest(t,dual,perfect)
        Log.i(TAG,"$text feeds=$feeds score=$score")
    }
    private fun openGift(t:Float) {
        opened=t
        previewPull=-1f
        starts.fill(null)
        sound?.release()
        sound=android.media.MediaPlayer.create(context,com.trae.pico.christmas.R.raw.stardust)
        if(musicBox){sound?.setVolume(.34f,.34f);cue(3)}
        sound?.apply { isLooping=true;start();Log.i(TAG,"Music Stardust duration=$duration") }
    }
    private fun preview(key:Int,t:Float) {
        Log.i(TAG,"Preview $key")
        previewRound=true
        previewHit=if(key==1)-20f else t
        if(key==1 || opened<0 || ended || t-opened<3.21f){
            begin=-1f
            ended=false
            unlock.fill(-1f)
            starts.fill(null)
            players.forEach { it.held=false;it.flying=false;it.closed=false;it.launch=-10f }
            center=eye
            baseYaw=yaw
            ready=true
            focus=t-2.45f
            previewPull=-1f
            if(key==1){
                sound?.release()
                sound=null
                opened=-1f
                previewPull=t
            }else opened=t-4f
        }
    }
    private fun arc(from:Vector3,u:Float):Vector3 {
        val control=Vector3.lerp(from,target,.42f)+Vector3.UP*.36f
        return Vector3.lerp(Vector3.lerp(from,control,u),Vector3.lerp(control,target,u),u)
    }
    private fun highlight(i:Int,p:Vector3,near:Boolean,r:Float){
        if(near)highlights[i].pose(p+offset(0f,0f,.012f),r,yaw*57.29578f,pitch=90f)
        else highlights[i].hide()
    }
    private fun play(t:Float) {
        if(begin>=0)return
        begin=t
        ended=false
        feeds=0
        combo=0
        score=0
        lastLap=-1
        hit=-20f
        twinHit=-20f
        questIdx=0;questProg=0;questDone=-20f;questTotal=0;strength=1f
        bonusOn=false;bonusFlying=false;bonusAt=-20f;bonusN=0
        roundTicks=0
        Log.i(TAG,"Round started")
    }
    private fun input(i:Int,g:Catcher,pinch:HandPinch?,pose:HandPose?,t:Float,elapsed:Float) {
        val side=2*i-1
        val wave=1f+floor(elapsed/15f).coerceIn(0f,2f)
        val phase=t*(1.3f+.45f*wave)+i*2.5f
        val spawn=eye+offset(side*.089f+(if(wave>=2f).07f*sin(t*1.3f+i*3f) else 0f),-.085f+(if(wave>=2f).05f*cos(t*1.1f+i*2f) else 0f),-.53f+(if(wave>=2f).04f*sin(t*.9f+i) else 0f))
        val near=t-g.launch>FLIGHT+.24f && !ended && !g.held && !g.flying && pinch!=null &&
            Vector3.distance(spawn,pinch.pinchPose.position)<=STAR_RADIUS+.035f
        highlight(i,spawn,near,.059f)
        val valid=pose!=null && pinch!=null && Vector3.distance(pinch.pinchPose.position,eye)<1.35f
        g.lightHand(if(valid && !ended)pose else null,t,yaw*57.29578f)
        g.sparks.forEach { it.hide() }
        if(!valid) {
            if(t-g.lastSeen>.18f) {
                if(g.held) Log.i(TAG,"tracking lost: dropped $i")
                g.held=false
                g.closed=false
            }
        } else if(!ended) {
            g.lastSeen=t
            val p=pinch!!.pinchPose.position
            if(elapsed>=30f && !g.held && !g.flying && pinch.pinchValue<.4f){
                val dt=t-g.prevT
                if(dt in .005f..0.2f && Vector3.distance(p,g.prev)/dt>1.5f && t-g.sweepT>.45f){
                    g.sweepT=t
                    play(t)
                    award(t,false,false,true)
                }
            }
            g.prev=p
            g.prevT=t
            if(!g.held && !g.flying && pinch.pinchValue>.64f) {
                g.closed=true
                if(t-g.launch>FLIGHT+.24f && Vector3.distance(spawn,p)<=STAR_RADIUS) {
                    play(t)
                    g.held=true
                    g.grab=p
                    g.peakLift=0f
                    g.dual=false
                    val other=players[1-i]
                    if(other.held){other.dual=true;g.dual=true}
                    Log.i(TAG,"Grab $i $p")
                }
            }
            if(g.closed && pinch.pinchValue<.32f) {
                g.closed=false
                if(g.held) {
                    g.held=false
                    val lift=max(g.peakLift,p.y-g.grab.y)
                    if(lift>=LIFT){
                        g.from=g.last
                        g.perfect=lift>=.12f
                        g.launch=t
                        g.flying=true
                        Log.i(TAG,"Magnet $i lift=$lift dual=${g.dual}")
                    }
                }
            }
            if(g.held){
                g.last=p
                g.peakLift=max(g.peakLift,p.y-g.grab.y)
            }
        }
        val age=t-g.launch
        flightTrail[i].forEachIndexed { j,e ->
            val a=age-.035f*(j+1)
            if(!g.flying || a<0f)e.hide() else e.pose(arc(g.from,ease(a/FLIGHT)),1.9f*(1f-j/10f))
        }
        if(g.flying && age>=FLIGHT) {
            award(t,g.dual,g.perfect)
            g.flying=false
        }
        val u=ease(age/FLIGHT)
        val pos=when {
            g.held -> g.last
            g.flying -> arc(g.from,u)
            else -> spawn
        }
        val scale=when {
            g.held -> .052f
            g.flying -> .052f*(1-u*.7f)
            ended -> .001f
            else -> STAR_SCALE*ease((age-FLIGHT)/.24f)*(if(near)1.1f else 1f)
        }
        rings[i].pose(pos-offset(0f,0f,-.01f),scale*(1.07f+.085f*sin(t*4)),yaw*57.29578f,side*t*33)
        g.star.pose(pos,scale,yaw*57.29578f+24f*sin(phase),sin(phase)*19f+u*360f)
        if(g.held || g.flying) repeat(4){ j ->
            val a=t*9+j*1.57f
            g.sparks[j].pose(pos+offset(.044f*cos(a),.044f*sin(a),.02f*sin(2*a)),.67f)
        }
    }
    private fun winterLights(t:Float,body:Vector3,angle:Float){
        // The bank slopes down toward the tail. Fade each mote at both ends of its rise.
        snowDust.forEachIndexed { i,mote ->
            val phase=(i*.618034f+t*(.31f+.037f*(i%4)))%1f
            val x=-.34f+.59f*(i+.5f)/snowDust.size+.008f*sin(t*1.5f+i*4f)
            val y=.044f-.285f*x-.115f+.053f*phase+.006f*sin(i*7f)
            mote.pose(Vector3(x,y,.122f+.012f*sin(i*1.7f+t)),.001f+(.72f+.14f*(i%3))*sin(phase*3.14159f))
        }
        // Evaluate the same orbit slightly in the past, in the whale's moving frame.
        fun path(time:Float)=body+offset(.58f*cos(time*2),.46f+.09f*sin(time*3),.33f*sin(time*2),angle)
        sled.pose(path(t),max(.001f,.17f*growth(5,t)),angle*57.29578f+90f-t*114.59f)
        sledTrail.forEachIndexed { i,spark ->
            val u=(i+1f)/sledTrail.size
            val past=t-.05f-.32f*u
            val brightness=growth(5,past)*(1f-.82f*u)*(.92f+.18f*sin(6f*t+i*2.4f))
            if(brightness<=0f)spark.hide()
            else spark.pose(path(past)+Vector3.UP*(.006f*u*sin(i*3.7f+t*3f)-.012f*u*u),1.38f*brightness)
        }
    }
    private var musicBox=true
    private var shortTake=false
    private lateinit var warmSnow:Entity
    private lateinit var shortWish:Entity
    private lateinit var glyphPoints:List<Vector3>
    private var cloudContact:Vector3?=null
    private val cloudHands=arrayOfNulls<Vector3>(2)
    private var cloudFrame=-1f
    private lateinit var skyMaterials:List<Material>
    private lateinit var contactRings:List<Pair<Entity,UnlitMaterial>>
    private lateinit var contactDust:List<List<Entity>>
    private lateinit var wishDust:List<Entity>
    private lateinit var warmSteam:List<Entity>
    private val contactPositions=arrayOfNulls<Vector3>(4)
    private val contactTimes=FloatArray(4)

    private fun cloudGesture(center:Vector3,hands:List<HandPinch?>,time:Float):Vector3? {
        var hit:Vector3?=null
        val radius=PeaceConfig.STARDUST_ORB_TOUCH_RADIUS
        for(i in hands.indices){
            val hand=hands[i]
            val point=hand?.pinchPose?.position
            val previous=cloudHands[i]
            cloudHands[i]=point
            if(hand==null || point==null)continue
            hit=hit ?: rayContact(center,point,radius)
            if(hit==null && previous!=null && time-cloudFrame in .001f.. .12f){
                val motion=point-previous
                val length=Vector3.dot(motion,motion)
                if(length>.00001f){
                    val along=(Vector3.dot(center-previous,motion)/length).coerceIn(0f,1f)
                    val nearest=previous+motion*along
                    if(Vector3.distance(nearest,center)<radius)hit=nearest
                }
            }
        }
        cloudFrame=time
        return hit
    }

    private fun renderWishCloud(t:Float,age:Float,mouth:Vector3,hands:List<HandPinch?>,body:Vector3,heading:Float){
        if(rewardOrigin==null)rewardOrigin=mouth
        val yawDegrees=yaw*57.29578f
        val rest=eye+offset(0f,PeaceConfig.STARDUST_ORB_REST_HEIGHT,-PeaceConfig.STARDUST_ORB_REST_DISTANCE)
        val pop=t-revealed
        val travel=ease(age/1.15f)
        val hover=offset(.010f*sin(t*2.1f),.018f*sin(t*2.5f),0f)
        val orbCenter=Vector3.lerp(rewardOrigin!!,rest,travel)+Vector3.UP*(.095f*sin(travel*3.14159f))+hover
        orb.hide()
        bloom.hide()
        whaleRipple.first.hide()
        if(revealed<0f){
            val fadeIn=ease(age/.55f)
            val rview=(eye-orbCenter).normalize()
            val rang=atan2(rview.x,rview.z)*57.29578f
            val rpitch=-asin(rview.y.coerceIn(-1f,1f))*57.29578f
            // 3 layered radial-feathered soft glow sprites replacing solid white ball & hard thin ring
            orbGlows.forEachIndexed { idx,(ge,gm) ->
                val baseAlpha=if(idx==0) .85f else if(idx==1) .52f else .28f
                val pulse=1f+.12f*sin(t*(2.1f-idx*.35f)+idx*1.4f)
                val layerScale=(.58f+idx*.44f)*fadeIn*pulse
                gm.setOpacity(baseAlpha*fadeIn)
                ge.pose(orbCenter+rview*(.012f*idx),max(.001f,layerScale),rang,pitch=rpitch,tilt=t*(24f-idx*16f))
            }
        }else{
            val burstFade=1f-ease(pop/.38f)
            if(burstFade>.01f){
                val rview=(eye-orbCenter).normalize()
                val rang=atan2(rview.x,rview.z)*57.29578f
                val rpitch=-asin(rview.y.coerceIn(-1f,1f))*57.29578f
                orbGlows.forEachIndexed { idx,(ge,gm) ->
                    val baseAlpha=if(idx==0) .85f else if(idx==1) .52f else .28f
                    gm.setOpacity(baseAlpha*burstFade)
                    ge.pose(orbCenter+rview*(.012f*idx),(.58f+idx*.44f)*(1f+1.1f*ease(pop/.38f)),rang,pitch=rpitch)
                }
            }else orbGlows.forEach { (ge,gm) -> gm.setOpacity(0f); ge.hide() }
        }
        wishDust.forEachIndexed { i,mote ->
            val seed=i*2.39996f
            val growth=ease((age-i*.005f)/(.82f+.14f*sin(seed)))
            if(growth<=0f){
                mote.park()
                return@forEachIndexed
            }
            val phase=t*(1.05f+.12f*(i%5))+seed
            val spread=(.032f+.092f*(i%11)/10f)*growth
            val cloud=offset(spread*cos(phase),.52f*spread*sin(seed*2f+t),.46f*spread*sin(phase))
            val position=if(revealed<0f) orbCenter+cloud else {
                val scatter=ease(pop/.30f)
                val gather=ease((pop-.24f)/.85f)
                val burst=cloudContact!!+cloud*(1f+2.1f*scatter)+offset(.10f*cos(seed),.085f*sin(seed),.03f*sin(2*seed))*scatter
                val trailAngle=TAU*(i.toFloat()/wishDust.size)+t*.72f
                val orbitPos=body+offset(.68f*cos(trailAngle),.08f*sin(2f*trailAngle+t*1.6f)+.04f*sin(seed),.44f*sin(trailAngle),heading)
                Vector3.lerp(burst,orbitPos,gather)
            }
            val fade=if(revealed<0f)1f else .32f+.68f*(1f-ease((pop-4.8f)/1.6f))
            val s=(.65f+.65f*abs(sin(t*5f+seed)))*fade*growth
            mote.pose(position,max(.001f,s),yawDegrees)
        }
        if(shortTake && revealed>=0f && pop<6.8f){
            // Stage 2 Climax: Kunpeng blowhole stardust pillar + whale song
            val pFade=ease(pop/.35f)*(1f-ease((pop-3.8f)/3.0f))
            blowholePillar.forEachIndexed { idx,e ->
                if(pFade<=.01f){e.park();return@forEachIndexed}
                val u=((pop*.55f+idx*.062f)%1f)
                val a=idx*2.39996f+pop*3.2f
                val spread=.018f+.14f*u*u
                val bh=body+offset(-.26f,.08f,0f,heading)
                val pp=bh+offset(spread*cos(a),.88f*u*pFade,spread*sin(a),heading)
                e.billboard(pp,(.9f+1.1f*(1f-u))*pFade)
            }
        }else blowholePillar.forEach { it.park() }
        if(revealed>=0f && pop in .18f..4.2f){
            val wRise=ease((pop-.18f)/.48f)*(1f-ease((pop-3.2f)/1.0f))
            val wPos=eye+offset(0f,-.18f+.008f*sin(2.5f*pop),-.74f)
            shortWish.pose(wPos,max(.001f,.68f*wRise*(1f+.015f*sin(3f*pop))),yawDegrees,pitch=14f)
        }else shortWish.hide()
        if(revealed<0f){
            val hit=cloudGesture(orbCenter,hands,t)
            if(age>=.67f && hit!=null){
                cloudContact=orbCenter
                revealed=t
                contactEffect(3,hit,t)
                cue(2)
                cue(3)
                haptic(140,230)
                Log.i(TAG,"MusicBox wish 心想事成 stardust")
            }
        }
    }

    private fun rayContact(center:Vector3, fingertip:Vector3, radius:Float):Vector3? {
        val delta=fingertip-eye
        if(Vector3.dot(delta,delta) !in .025f..2f)return null
        if(Vector3.distance(fingertip,center)<=radius)return fingertip
        val direction=delta.normalize()
        val depth=Vector3.dot(center-eye,direction)
        val miss=Vector3.distance(center,eye+direction*depth)
        if(depth<.24f || miss>=radius)return null
        return eye+direction*(depth-sqrt(radius*radius-miss*miss))
    }

    private fun contactEffect(index:Int, point:Vector3, time:Float) {
        contactPositions[index]=point
        contactTimes[index]=time
    }

    private fun renderContacts(time:Float) {
        contactRings.forEachIndexed { index,(ring,material) ->
            val point=contactPositions[index] ?: return@forEachIndexed
            val u=(time-contactTimes[index])/.76f
            if(u>=1f){
                ring.hide()
                contactDust[index].forEach { it.park() }
                contactPositions[index]=null
                return@forEachIndexed
            }
            val view=(eye-point).normalize()
            val angle=atan2(view.x,view.z)
            val fade=1f-ease(u)
            material.setOpacity(fade)
            ring.pose(point+view*.025f,.035f+.123f*ease(u),angle*57.29578f,
                pitch=-asin(view.y.coerceIn(-1f,1f))*57.29578f)
            contactDust[index].forEachIndexed { i, mote ->
                val a=i*2.39996f
                val spread=.016f+(.055f+.044f*(i%4)/3f)*ease(u)
                mote.particle(point+view*.028f+offset(spread*cos(a),spread*sin(a)-.04f*u*u,0f,angle),
                    (1.5f+.5f*(i%3))*fade)
            }
        }
    }
    private lateinit var skies:List<Entity>
    private lateinit var prism:Entity
    private lateinit var drops:List<Entity>
    private val releasePoints=arrayOfNulls<Vector3>(8)
    private val landing=arrayOfNulls<Vector3>(8)
    private val launches=arrayOfNulls<Vector3>(8)
    private val launchTime=FloatArray(8){-1f}
    private val previousHands=arrayOfNulls<Vector3>(2)
    private var caughtCount=0
    private var lastCatch=-100f
    private var leapAt=-100f
    private var skyLevel=-1
    private var attention=0f
    private var drift=3.21f
    private var lastFrame=-1f
    private var trainExtra=0f
    private var rewardOrigin:Vector3?=null
    private var whaleBody:Vector3?=null
    private var attentionLogged=false

    // Project the hand ray onto the target depth. Also sweep the previous hand
    // segment so that one slow emulator frame cannot skip a star.
    private fun touches(p:Vector3,hands:List<HandPinch?>,radius:Float):Boolean {
        for(i in hands.indices){
            val hand=hands[i]?.pinchPose?.position?:continue
            val ray=hand-eye
            val len2=Vector3.dot(ray,ray)
            if(len2 !in .025f..1.65f)continue
            val projected=eye+ray*(Vector3.dot(p-eye,ray)/len2).coerceIn(.85f,2.8f)
            if(Vector3.distance(projected,p)<radius || Vector3.distance(hand,p)<radius)return true
            val prev=previousHands[i]?:continue
            val d=hand-prev
            val dd=Vector3.dot(d,d)
            if(dd in .00001f.. .18f){
                val u=(Vector3.dot(p-prev,d)/dd).coerceIn(0f,1f)
                if(Vector3.distance(prev+d*u,p)<radius)return true
            }
        }
        return false
    }
    private fun sleighAt(home:Vector3,seconds:Float):Vector3 {
        val enter=1f-ease(seconds/1.4f)
        val exit=ease((seconds-12f)/3f)
        return home+offset(.88f*sin(seconds*.59f-1.32f)-.98f*enter+2.7f*exit,
            .76f+.15f*sin(seconds*1.45f)+.85f*exit,-1.65f+.32f*sin(seconds*.76f)+1.9f*exit,baseYaw)
    }
    private fun shortSleighAt(home:Vector3,u:Float):Vector3 {
        // Low, 4.8s sweeping arc diagonally above the whale, well inside camera framing.
        val p=(u.coerceIn(0f,1f))
        val q=1f-p
        val p0=offset(-1.65f,0.42f+PeaceConfig.SCENE_HEIGHT_OFFSET,-1.85f+PeaceConfig.SCENE_DISTANCE_OFFSET,baseYaw)
        val p1=offset(0.05f,0.52f+PeaceConfig.SCENE_HEIGHT_OFFSET,-1.32f+PeaceConfig.SCENE_DISTANCE_OFFSET,baseYaw)
        val p2=offset(1.65f,0.58f+PeaceConfig.SCENE_HEIGHT_OFFSET,-1.55f+PeaceConfig.SCENE_DISTANCE_OFFSET,baseYaw)
        return home+p0*(q*q)+p1*(2f*q*p)+p2*(p*p)+Vector3.UP*(.028f*sin(p*10f))
    }
    private fun playStars(t:Float,end:Float,home:Vector3,mouth:Vector3,hands:List<HandPinch?>){
        drops.forEachIndexed { i,star ->
            val birth=.42f+1.2f*i
            val age=end-birth
            if(age<0f || launchTime[i]==-2f)return@forEachIndexed
            if(releasePoints[i]==null){
                releasePoints[i]=sleighAt(home,birth)
                val x=if(i%2==0)-.19f else .19f
                landing[i]=eye+offset(x+.047f*sin(3.7f*i),-.265f-.035f*cos(i*2f),-.59f-.034f*(i%3))
                Log.i(TAG,"MusicBox drop $i at $end")
            }
            if(launchTime[i]<0f){
                val u=(age/2.08f).coerceIn(0f,1f)
                val p=Vector3.lerp(releasePoints[i]!!,landing[i]!!,1f-(1-u)*(1-u))+
                    offset(.055f*sin(u*TAU),.011f*sin(4*age),0f)
                if(age>=5.08f){
                    star.hide();launchTime[i]=-2f
                    return@forEachIndexed
                }
                star.pose(p,.084f*ease(age/.28f)*(1f-ease((age-4.82f)/.26f))+.001f,
                    yaw*57.29578f+21f*sin(t*2+i),age*34f)
                if(age<.85f || !touches(p,hands,.20f))return@forEachIndexed
                launches[i]=p
                launchTime[i]=t
                sfx(i,t)
            }
            val u=(t-launchTime[i])/.78f
            val from=launches[i]!!
            val control=Vector3.lerp(from,mouth,.54f)+offset(if(i%2==0)-.17f else .17f,.33f,0f)
            fun curve(f:Float)=Vector3.lerp(Vector3.lerp(from,control,f),Vector3.lerp(control,mouth,f),f)
            for(j in 0..7){
                val tail=dots[i*8+j]
                val a=u-j*.029f
                if(a in 0f..1f && u<1f)tail.particle(curve(a),2.6f-.28f*j) else tail.park()
            }
            if(u<1f){
                star.pose(curve(u),.115f-.054f*u,yaw*57.29578f,360f*u)
            }else{
                star.hide();launchTime[i]=-2f
                caughtCount++
                lastCatch=t
                cue(2)
                whistle?.apply { if(isPlaying)seekTo(0) else start() }
                if(caughtCount==5){leapAt=t;cue(3)}
                else cue(4)
                Log.i(TAG,"MusicBox caught $caughtCount at $end")
            }
        }
        for(i in hands.indices)previousHands[i]=hands[i]?.pinchPose?.position
    }
    private lateinit var leadDeer:Entity
    private lateinit var crystals:List<Entity>
    private lateinit var orb:Entity
    private lateinit var wishes:List<Entity>
    private val proxies=mutableListOf<Entity>()
    private val cues=mutableListOf<android.media.MediaPlayer>()
    private val touched=FloatArray(3){-1f}
    private val contacts=arrayOfNulls<Vector3>(6)
    private var finale=-1f
    private var revealed=-1f
    private var ambientTouchAt=-10f
    private var wishIndex=-1
    private fun cue(i:Int){
        cues[i].apply { if(isPlaying)seekTo(0) else start() }
    }
    private fun showWish(){
        val titles=listOf("星河顺遂","平安喜乐","一路生花","岁岁安康","好运连连","心想事成","鲸海拾光","极光入梦")
        wishIndex=if(shortTake) 5 else if(caughtCount>=5)(6..7).random() else (0..5).random()
        Log.i(TAG,"MusicBox wish "+titles[wishIndex])
    }
    private fun musicScene(t:Float,home:Vector3,pinch:List<HandPinch?>){
        val age=t-opened
        val deg=baseYaw*57.29578f
        val up=if(shortTake) elasticOut((age-3.70f)/.35f) else ease((age-3.21f)/.75f)
        val end=if(finale<0f)-1f else t-finale
        val flightEnd=if(shortTake) 6f else 15f
        val giftAt=flightEnd+.65f
        val close=ease((end-(flightEnd-(if(shortTake) 1.6f else .8f)))/1.65f)
        val pop=if(revealed<0f)-1f else t-revealed
        val settle=ease(pop/1.2f)
        val quiet=ease((pop-4.2f)/2.8f)
        val dt=if(lastFrame<0f)0f else (t-lastFrame).coerceIn(0f,.12f)
        lastFrame=t
        val watch=whaleBody ?: (home+offset(.075f,-.049f,-1.36f,baseYaw))
        val near=max(ease((1.28f-Vector3.distance(eye,watch))/.55f),
            if(touches(watch,pinch,.40f))1f else 0f)
        attention+=(near-attention)*(1f-exp(-dt*4f))
        if(attention>.55f && !attentionLogged){
            attentionLogged=true
            Log.i(TAG,"MusicBox whale noticed player")
        }
        drift+=dt*(1f-.58f*attention-.31f*quiet)
        val pulse=t-lastCatch
        val happy=sin(3.14159f*(pulse/.73f).coerceIn(0f,1f)).coerceAtLeast(0f)
        val jump=ease((t-leapAt)/.86f)*(1f-ease((t-leapAt-.86f)/1.27f))
        val restingY=-.049f+PeaceConfig.WHALE_ELEVATION_OFFSET+PeaceConfig.SCENE_HEIGHT_OFFSET
        val breathY=if(shortTake) .036f*sin(t*1.28f)+.014f*sin(t*2.45f) else 0f
        val idle=home+offset(.075f+(.073f+.41f*quiet)*sin(drift*.88f),
            -.049f+.033f*sin(drift*1.67f)+.012f*sin(age*2.3f)+.12f*quiet,
            -1.36f-.32f*quiet+.135f*quiet*cos(drift)+PeaceConfig.SCENE_DISTANCE_OFFSET,baseYaw)
        val front=eye+offset(.35f+.043f*sin(drift),.11f+.08f*settle+.022f*sin(age*1.8f),-1.09f-.45f*settle)
        val body=if(shortTake){
            // Ambient Mode: once wish orb is popped, smoothly transition into a calm, slow upper-middle room cruise.
            val ambientU=if(pop>=0f) ease((pop-1.2f)/2.8f) else 0f
            val glideX=.075f+(.24f*(1f-.25f*ambientU))*sin(drift*(.52f-.18f*ambientU))
            val glideZ=-1.42f+PeaceConfig.SCENE_DISTANCE_OFFSET+.16f*cos(drift*(.44f-.12f*ambientU))-.16f*ambientU
            val resting=home+offset(glideX,restingY+.12f*ambientU+breathY,glideZ,baseYaw)
            resting+nuzzleOffset
        }else Vector3.lerp(idle,front,close*(1f-quiet))+Vector3.UP*(.16f*jump+.055f*happy)
        whaleBody=body
        val toViewer=eye-body
        val turn=atan2(Vector3.dot(toViewer,offset(0f,0f,1f,baseYaw)),
            -Vector3.dot(toViewer,offset(1f,0f,0f,baseYaw))).coerceIn(-.39f,.39f)
        // 0.5 Hz (3.14159 rad/s) sinusoidal spine/tail wave; slower & calmer in Ambient Mode.
        val swimWave=3.14159f*t
        val ambientCalm=if(shortTake && pop>=0f) 1f-.28f*ease((pop-1.2f)/2.8f) else 1f
        val heading=baseYaw+(if(shortTake) .26f+islandUserYaw+nuzzleHeading+.10f*ambientCalm*sin(swimWave) else 0f)+.22f*sin(drift*1.15f)*(1f-attention)+turn*attention+.11f*happy*sin(9f*pulse)
        val size=(if(shortTake) (1.28f+.04f*cos(drift*1.28f))*(1f+.04f*happy)*islandUserScale else (1.22f+.05f*cos(drift*1.22f))*(1f+.058f*happy))
        val pitch=if(shortTake) 2.2f*ambientCalm*sin(swimWave-1.1f) else 0f
        val roll=(if(shortTake) 2.8f*ambientCalm*cos(swimWave-.6f) else 4f*cos(drift*1.64f))-19f*jump-6f*happy
        island.pose(body,max(.001f,size),heading*57.29578f,roll,pitch)
        if(shortTake){
            val climaxBoost=if(pop in 0f..5.5f) 1f+.32f*sin(3.14159f*(pop/5.5f)) else 1f
            val flap=18f*ambientCalm*sin(swimWave)
            val sweep=10f*ambientCalm*cos(swimWave)
            wingL.pose(Vector3(-.04f,.18f,-.26f),1.45f*climaxBoost,-sweep,-flap)
            wingR.pose(Vector3(-.04f,.18f,.26f),1.45f*climaxBoost,sweep,flap)
        }else{wingL.hide();wingR.hide()}
        fun whalePoint(x:Float,y:Float,z:Float):Vector3 {
            val a=roll*TAU/360f
            return body+offset((x*cos(a)-y*sin(a))*size,(x*sin(a)+y*cos(a))*size,z*size,heading)
        }
        val mouth=whalePoint(-.39f,-.077f,.09f)
        val hut=whalePoint(-.165f,.115f,.05f)
        val treePos=whalePoint(-.045f,.12f,0f)
        // Pull the whole train set back before the wish opens, including the steam path.
        val retreat=ease((end-(flightEnd+.45f))/1.45f)
        val railBase=home+offset(0f,(if(shortTake) -.45f else -.33f+.145f*retreat)+PeaceConfig.SCENE_HEIGHT_OFFSET,-1.68f-.68f*retreat+PeaceConfig.SCENE_DISTANCE_OFFSET,baseYaw)
        val trainAge=max(0f,t-touched[1])
        trainExtra+=dt*2.3f*happy
        val ang=.25f+trainExtra+if(touched[1]<0f).04f*sin(age*2f) else 2.58f*trainAge-.41f*ease(trainAge/.45f)
        fun engine(a:Float)=railBase+offset(.739f*sin(a),.012f,.739f*cos(a),baseYaw)
        val car=engine(ang)
        val targets=listOf(hut,car+Vector3.UP*.092f,mouth+Vector3.UP*.034f)
        if(shortTake){
            dial.hide()
            val sofaY=home.y-.34f+PeaceConfig.SCENE_HEIGHT_OFFSET
            sofaShadowCatcher.pose(Vector3(body.x,sofaY,body.z),1f,deg)
            shadow.pose(Vector3(body.x,sofaY+.002f,body.z),.82f*islandUserScale,deg)
            val causticSky=ease(end/PeaceConfig.AURORA_FADE_IN_SEC)
            causticsDecal.second.setOpacity(.30f+.20f*causticSky)
            causticsDecal.first.pose(Vector3(body.x,sofaY+.005f,body.z),(.95f+.08f*sin(t*1.2f))*islandUserScale,deg+t*14f,pitch=90f)
            // Spatial Gesture 1: Two-hand pinch free scaling + one-hand pinch rotation of the whale island.
            if(end<giftAt){
                val p0=pinch.getOrNull(0)
                val p1=pinch.getOrNull(1)
                if(p0!=null && p1!=null && p0.pinchValue>.62f && p1.pinchValue>.62f){
                    val d=Vector3.distance(p0.pinchPose.position,p1.pinchPose.position).coerceAtLeast(.04f)
                    if(twoHandPinchDist<0f){
                        twoHandPinchDist=d
                        twoHandStartScale=islandUserScale
                        haptic(30,120)
                    }else{
                        islandUserScale=(twoHandStartScale*(d/twoHandPinchDist)).coerceIn(.55f,2.35f)
                    }
                    grabHandIdx=-1
                }else{
                    twoHandPinchDist=-1f
                    if(grabHandIdx>=0){
                        val gh=pinch.getOrNull(grabHandIdx)
                        val gp=gh?.pinchPose?.position
                        if(gh==null || gp==null || gh.pinchValue<.42f)grabHandIdx=-1
                        else{
                            islandUserYaw=(grabStartYaw+(gp.x-grabStartHand.x)*3.2f).coerceIn(-1.4f,1.4f)
                            islandUserScale=(grabStartScale+(gp.y-grabStartHand.y)*1.4f).coerceIn(.55f,2.35f)
                        }
                    }
                    if(grabHandIdx<0){
                        for(hi in pinch.indices){
                            val gh=pinch[hi] ?: continue
                            val gp=gh.pinchPose.position
                            if(gh.pinchValue>.68f && Vector3.distance(gp,eye)<1.2f && Vector3.distance(gp,body)<1.2f){
                                grabHandIdx=hi;grabStartHand=gp;grabStartYaw=islandUserYaw;grabStartScale=islandUserScale
                                haptic(30,120)
                                break
                            }
                        }
                    }
                }
                // Intimate hand-nuzzle & guide: when open hand nears whale head, whale leans in to nuzzle & turns with gesture.
                val headTarget=whalePoint(-.36f,-.04f,0f)
                var nuzzled=false
                for(hi in pinch.indices){
                    val gh=pinch[hi] ?: continue
                    val hp=gh.pinchPose.position
                    if(gh.pinchValue<.5f && Vector3.distance(hp,headTarget)<.44f){
                        val pullToHand=(hp-headTarget)*.38f
                        nuzzleOffset=Vector3.lerp(nuzzleOffset,pullToHand,1f-exp(-dt*4.5f))
                        val prevH=nuzzleLastHand
                        nuzzleLastHand=hp
                        if(prevH!=null && dt>.001f){
                            val moveX=hp.x-prevH.x
                            nuzzleHeading=(nuzzleHeading+moveX*2.6f).coerceIn(-.65f,.65f)
                        }
                        nuzzled=true
                        break
                    }
                }
                if(!nuzzled){
                    nuzzleLastHand=null
                    nuzzleOffset=Vector3.lerp(nuzzleOffset,Vector3.ZERO,1f-exp(-dt*2.5f))
                    nuzzleHeading*=exp(-dt*1.8f)
                }
            }else{grabHandIdx=-1;twoHandPinchDist=-1f;nuzzleOffset=Vector3.ZERO;nuzzleHeading=0f}
            // Spatial Gesture 2: Wave other hand past the Christmas tree for speed-reactive snow & chimes.
            for(hi in pinch.indices){
                val hp=pinch[hi]?.pinchPose?.position
                val prev=prevWaveHands[hi]
                prevWaveHands[hi]=hp
                if(hp==null || prev==null || hi==grabHandIdx || dt<=.001f)continue
                val speed=Vector3.distance(hp,prev)/dt
                val hitTree=rayContact(treePos,hp,.28f)
                if(hitTree!=null && speed>.32f && t-treeWaveTime>.45f){
                    treeWaveTime=t
                    treeWaveSpeed=(speed/1.2f).coerceIn(.4f,1.8f)
                    sfx((4..9).random(),t)
                    contactEffect(1,hitTree,t)
                    haptic(40,140)
                    if(touched[1]<0f)touched[1]=t
                    Log.i(TAG,"MusicBox tree wave speed=$speed")
                }
            }
        }
        if(finale<0f && shortTake){
            val zones=listOf(
                listOf(hut to PeaceConfig.HOUSE_TOUCH_RADIUS),
                listOf(treePos to PeaceConfig.TRAIN_TOUCH_RADIUS),
                listOf(whalePoint(-.35f,-.096f,.115f) to PeaceConfig.WHALE_TOUCH_RADIUS, whalePoint(-.115f,-.067f,.149f) to PeaceConfig.WHALE_TOUCH_RADIUS)
            )
            for(hand in pinch){
                val finger=hand?.pinchPose?.position ?: continue
                val hit=zones.flatMapIndexed { i, patches ->
                    patches.mapNotNull { (position,radius) -> rayContact(position,finger,radius)?.let { i to it } }
                }.minByOrNull { (_, point) -> Vector3.distance(eye,point) } ?: continue
                val (i,point)=hit
                if(touched[i]>=0f)continue
                touched[i]=t
                contactEffect(i,point,t)
                cue(i)
                if(i==1)whistle?.start()
                if(i==2)lastCatch=t
                haptic(55,155)
                Log.i(TAG,"MusicBox touch $i at $age")
            }
        }else if(shortTake && revealed>=0f && pop>=1.5f && t-ambientTouchAt>.9f){
            // Ambient Mode: gentle, repeatable touch responses on cabin, tree, and whale anytime.
            val zones=listOf(
                listOf(hut to PeaceConfig.HOUSE_TOUCH_RADIUS),
                listOf(treePos to PeaceConfig.TRAIN_TOUCH_RADIUS),
                listOf(whalePoint(-.35f,-.096f,.115f) to PeaceConfig.WHALE_TOUCH_RADIUS, whalePoint(-.115f,-.067f,.149f) to PeaceConfig.WHALE_TOUCH_RADIUS)
            )
            for(hand in pinch){
                val finger=hand?.pinchPose?.position ?: continue
                val hit=zones.flatMapIndexed { i, patches ->
                    patches.mapNotNull { (position,radius) -> rayContact(position,finger,radius)?.let { i to it } }
                }.minByOrNull { (_, point) -> Vector3.distance(eye,point) } ?: continue
                val (i,point)=hit
                ambientTouchAt=t
                contactEffect(i,point,t)
                cue(i)
                if(i==1){ whistle?.start(); treeWaveTime=t; treeWaveSpeed=1.1f }
                if(i==2) lastCatch=t
                haptic(45,140)
                Log.i(TAG,"MusicBox ambient touch $i at $age")
                break
            }
        }else if(finale<0f){
            for(i in 0..2){
                if(touched[i]>=0f)continue
                val d=targets[i]-eye
                val anchor=eye+d*(.55f/max(.3f,Vector3.dot(d,offset(0f,0f,-1f))))
                highlights.getOrNull(i)?.pose(targets[i]+offset(0f,0f,.06f),.097f+.028f*sin(4f*t+i),deg,pitch=90f)
                for(j in 0..1){
                    val p=pinch[j]?.pinchPose?.position
                    val k=i*2+j
                    if(p==null || min(Vector3.distance(anchor,p),Vector3.distance(targets[i],p))>.108f){
                        contacts[k]=null
                        continue
                    }
                    val first=contacts[k]?:p
                    contacts[k]=first
                    val across=abs(Vector3.dot(p-first,offset(1f,0f,0f)))
                    if(i==1 && (across<.035f || across<abs(p.y-first.y)))continue
                    if(i==2 && (across<.048f || across<abs(p.y-first.y)))continue
                    touched[i]=t
                    highlights.getOrNull(i)?.hide()
                    cue(i)
                    if(i==1)whistle?.start()
                    haptic(55,155)
                    Log.i(TAG,"MusicBox touch $i at $age")
                    break
                }
            }
        }
        if(finale<0f && touched.all{it>=0f}){
            finale=t
            cue(3)
            Log.i(TAG,"MusicBox finale $age")
        }
        val warmth=if(touched[0]<0f)0f else ease((t-touched[0])/.48f)
        if(shortTake){
            snow.hide()
            warmSnow.pose(Vector3.ZERO,max(.001f,.70f*up))
            // Scale contrast: miniature village (~25% smaller, clustered on whale back) so giant whale dominates.
            val hx=-.175f; val hz=.010f; val hy=saddleY(hx,hz)-.002f
            house.pose(Vector3(hx,hy,hz),max(.001f,.145f*up),20f,tilt=-roll,pitch=-pitch)
            // 6DoF head proximity triggers the half-ajar cabin door (28 deg) to swing wide open (102 deg),
            // with gentle breathing creak when half-ajar.
            val headNearCabin=Vector3.distance(eye,hut)<.78f
            val doorTarget=if(headNearCabin) 1f else 0f
            doorOpen+=(doorTarget-doorOpen)*(1f-exp(-dt*5.5f))
            houseDoor.pose(Vector3(-.11f,.02f,.29f),1f,28f+2.5f*sin(t*1.4f)+74f*doorOpen)
            houseInterior.pose(Vector3.ZERO,1f)
            hearthLight.components.set(PointLightComponent(Color4(1f,.64f,.26f,1f),
                (3.8f+1.8f*warmth+1.4f*doorOpen)*(.86f+.14f*sin(t*13f)+.06f*cos(t*21f)), 1.05f))
            val tx=-.048f; val tz=.002f; val ty=saddleY(tx,tz)-.003f
            // Spring/Damping tree sway reacting inversely to whale lateral velocity, gravity-aligned upright
            val whaleVelX=if(dt>.001f) (body.x-prevWhaleX)/dt else 0f
            prevWhaleX=body.x
            val springAcc=-28f*treeSpringYaw-4.5f*treeSpringVel-whaleVelX*14f
            treeSpringVel+=springAcc*dt
            treeSpringYaw=(treeSpringYaw+treeSpringVel*dt).coerceIn(-12f,12f)
            tree.pose(Vector3(tx,ty,tz),max(.001f,.245f*up),tilt=-roll+treeSpringYaw+2.0f*sin(t*1.3f),pitch=-pitch+1.5f*cos(t*1.1f))
            // Nordic chestnut deer: readable scale, hooves embedded ~8% into snow, dark contact shadow.
            val dx=.082f; val dz=.004f; val dy=saddleY(dx,dz)-.010f+.003f*abs(sin(t*2.2f))
            val breath=1f+.025f*sin(t*2.2f)
            deer.components[TransformComponent::class.java]?.apply {
                setPosition(Vector3(dx,dy,dz))
                setScaleVector(Vector3(max(.001f,.105f*up),max(.001f,.105f*up*breath),max(.001f,.105f*up)))
                setEulerAngles(EulerAngles(-pitch+1.6f*sin(t*2.2f),12f+4f*sin(t*.8f),-roll+1.2f*cos(t*2.2f)))
            }
            val lookCycle=(t%3.0f)/3.0f
            val lookEnv=ease((lookCycle-.08f)/.24f)*(1f-ease((lookCycle-.62f)/.30f))
            val headDir=if(((t/3.0f).toInt()%2)==0) 1f else -1f
            val headYaw=28f*lookEnv*headDir
            val headTwitch=if(lookEnv>.25f) 4.5f*sin(t*20f)*lookEnv else 0f
            val headPitch=7f*(1f-lookEnv)*sin(t*2.2f)-5f*lookEnv
            deerHead.pose(Vector3(0f,.60f,.055f),1f,headYaw,tilt=headTwitch+6f*lookEnv*headDir,pitch=headPitch)
            wishSign.pose(Vector3(-.108f,saddleY(-.108f,.050f)+.008f,.050f),.55f*up+.001f,28f)
            cabinShadow.pose(Vector3(hx,hy+.002f,hz),max(.001f,.054f*up),0f,-15.9f)
            pineShadow.pose(Vector3(tx,ty+.002f,tz),max(.001f,.048f*up),0f,-15.9f)
            deerShadow.pose(Vector3(dx,dy+.008f,dz),max(.001f,.040f*up),0f,-15.9f)
            // Low-altitude sea-cloud mist drifting gently around village base, snow rim & whale pectoral fins.
            whaleMist.forEachIndexed { j,e ->
                val u=(t*.16f+j.toFloat()/whaleMist.size)%1f
                val mx=-.42f+.78f*(j.toFloat()/whaleMist.size)+.04f*sin(t*.7f+j)
                val isBelly=(j%3==0)
                val my=if(isBelly) -.14f+.04f*sin(u*3.14159f) else saddleY(mx,0f)-.035f+.028f*sin(u*3.14159f)
                val mz=(if(j%2==0) 1f else -1f)*(.11f+.09f*sin(j*2.1f+t*.45f))
                val mpos=Vector3(mx,my,mz)
                e.pose(mpos,max(.001f,(.52f+.18f*(j%2))*up*sin(u*3.14159f)),yaw*57.29578f-heading*57.29578f)
            }
        }else{
            snow.pose(Vector3.ZERO,max(.001f,up))
            house.pose(Vector3(-.214f,.097f,.015f),.21f*up+.001f,20f)
            houseDoor.hide();houseInterior.hide()
            tree.pose(Vector3(-.055f,.058f,0f),.372f*up+.001f)
            deer.pose(Vector3(.125f,.01f,0f),.19f*up+.001f,12f)
            deerHead.pose(Vector3(0f,.54f,.06f),1f)
            sofaShadowCatcher.hide();causticsDecal.first.hide()
            wishSign.hide();cabinShadow.hide();pineShadow.hide();deerShadow.hide();whaleMist.forEach { it.hide() }
        }
        val firePulse=if(shortTake) .45f+.55f*warmth else warmth
        cabinGlow.pose(Vector3(-.175f,.105f,.075f),.001f+firePulse*(.060f+.014f*sin(12f*t)+.007f*cos(19f*t)),pitch=90f)
        // A solid star avoids writing a rectangular halo into the curtain's depth.
        treeStar.hide()
        val starAlive=if(shortTake) (if(touched[1]<0f) 1.25f else .35f+.35f*warmth) else warmth
        if(starAlive>0f){
            val starPulse=if(shortTake && touched[1]<0f) .054f+.014f*sin(t*3.8f) else .042f+.006f*sin(t*3.2f)
            val starPos=if(shortTake) Vector3(-.048f,saddleY(-.048f,.002f)-.003f+.235f*up,.002f) else Vector3(-.055f,.43f,0f)
            treeCrown.pose(starPos,starPulse*starAlive,22f*sin(t*2.8f),
                tilt=if(shortTake) -roll+treeSpringYaw+2.0f*sin(t*1.3f) else 0f,
                pitch=if(shortTake) -pitch+1.5f*cos(t*1.1f) else 0f)
        } else treeCrown.hide()
        val lightAlive=if(shortTake) .40f+.60f*warmth else warmth
        treeLights.forEachIndexed { i,e ->
            val u=i/28f
            val r=.42f*(1-u)+.05f
            // Alternating even/odd warm-yellow breathing wave
            val altPhase=if(i%2==0) 0f else 3.14159f
            e.particle(Vector3(r*cos(25*u),.12f+.8f*u,r*sin(25*u)),.001f+lightAlive*(3.0f+2.2f*sin(t*3.6f+altPhase+u*4f)))
        }
        val cap=Vector3(-.214f,.097f,.015f)+offset(.161f,1f,-.20f,20f*TAU/360f)*.21f
        chimney.forEachIndexed { j,e ->
            val u=(t*.62f+j.toFloat()/chimney.size)%1f
            val activeSmoke=if(shortTake) (.45f+.55f*warmth) else warmth
            if(activeSmoke<=0f)e.hide() else {
                val windX=.068f*u+.016f*sin(t*1.8f-u*4f)
                e.pose(cap+Vector3(windX,.135f*u,.015f*u),(.016f+.034f*u)*activeSmoke*(1-ease((u-.55f)/.45f)),pitch=90f)
            }
        }
        if(shortTake){
            rail.hide();train.hide()
            steam.forEach { it.hide() }
            warmSteam.forEach { it.park() }
        }else{
            rail.pose(railBase,.83f*up+.001f,deg)
            train.pose(car,.18f*up+.001f,deg+ang*57.29578f)
            steam.forEachIndexed { i,e ->
                val u=(t*2.35f+i.toFloat()/steam.size)%1f
                if(touched[1]<0f)e.hide() else e.pose(engine(ang+.08f-u)+Vector3.UP*(.175f+.148f*u),(.046f+.068f*u)*(1-ease((u-.54f)/.46f)),deg,pitch=90f)
            }
        }
        val song=if(touched[2]<0f)-1f else t-touched[2]
        if(shortTake){
            aurora.forEach { it.park() }
            if(song in 0f..1.45f && end<giftAt){
                val u=song/1.45f
                val view=(eye-body).normalize()
                val angle=atan2(view.x,view.z)
                whaleRipple.second.setOpacity(1f-ease(u))
                whaleRipple.first.pose(body+view*.18f,.12f+.50f*ease(u),angle*57.29578f,
                    pitch=-asin(view.y.coerceIn(-1f,1f))*57.29578f)
            }else if(end<giftAt) whaleRipple.first.hide()
        }else{
            whaleRipple.first.hide()
            aurora.forEachIndexed { i,e ->
                if(song<0f){e.park();return@forEachIndexed}
                val u=((if(pulse<.85f)pulse*1.16f else song*.46f)+(i/BAND_SIZE)/3f)%1f
                val a=TAU*(i%BAND_SIZE)/BAND_SIZE+song*.91f
                val r=.068f+.14f*sin(u*3.14159f)
                e.particle(body+offset(-.47f+1.04f*u+.65f*r*cos(a),-.085f-.14f*u+.76f*r*sin(a),.12f+.68f*r*cos(a),heading),
                    .01f+(.69f+happy*2.4f+.91f*(1-ease(song/3f)))*sin(u*3.14159f))
            }
        }
        if(!shortTake && end>=0f && end<flightEnd)playStars(t,end,home,mouth,pinch)
        if(shortTake) dots.forEachIndexed { i,e ->
            val age=end-i*.065f
            val fade=ease(age/.52f)*(1f-ease((age-1.75f)/1.4f))
            val seed=i*2.39996f
            if(fade<=0f) e.park() else e.particle(home+offset(
                1.22f*sin(seed)+.07f*sin(age*1.4f+seed),
                1.24f-.66f*age+.20f*cos(seed),-1.02f-.64f*(.5f+.5f*cos(seed)),baseYaw),
                fade*(.8f+.85f*abs(sin(age*4f+seed))))
        }
        val sky=ease(end/(if(shortTake) PeaceConfig.AURORA_FADE_IN_SEC else 1.7f))*(1f-(if(shortTake) .28f else .47f)*quiet)
        if(shortTake){
            rimLight.pose(home)
            // Cool cyan aurora rim/fill from front-left to sculpt 3D silhouette & wing edges.
            rimLight.components.set(DirectionalLightComponent(Color4(.28f,.94f,.96f,1f),360f+180f*sky,false))
            rimLight.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(-16f,deg+128f,0f))
        }
        if(end>=0f){
            val level=if(shortTake) 5 else if(quiet>.65f)0 else caughtCount
            if(level!=skyLevel){
                skies.getOrNull(skyLevel)?.hide()
                skyLevel=level
            }
            if(shortTake)skyMaterials.forEach { material ->
                when(material){
                    is PhysicallyBasedMaterial -> material.setOpacity(sky)
                    is UnlitMaterial -> material.setOpacity(sky)
                }
            }
            val skyHeight=if(shortTake) -.25f+PeaceConfig.SCENE_HEIGHT_OFFSET else -.6f*sky+.55f*(1-sky)
            skies[level].pose(home+Vector3.UP*skyHeight,1f,deg+end*3.5f)
            if(end<flightEnd){
                if(shortTake){
                    val u=(end/flightEnd).coerceIn(0f,1f)
                    val fly=shortSleighAt(home,u)
                    val dir=shortSleighAt(home,min(1f,u+.025f))-fly
                    val flatLen=hypot(dir.x.toDouble(),dir.z.toDouble()).toFloat().coerceAtLeast(.001f)
                    val fwdX=dir.x/flatLen
                    val fwdZ=dir.z/flatLen
                    val sledYaw=atan2(-fwdZ,fwdX)*57.29578f
                    val deerYaw=atan2(fwdX,fwdZ)*57.29578f
                    val appear=ease(end/PeaceConfig.SLEIGH_FADE_IN_SEC)
                    val sweep=1f-ease((end-(flightEnd-1.2f))/1.2f)
                    val lead=fly+Vector3(fwdX*.18f,.01f+.018f*sin(7f*end),fwdZ*.18f)
                    sled.pose(fly,.13f*appear*sweep,sledYaw,6f*sin(end*3f))
                    leadDeer.pose(lead,.11f*appear*sweep,deerYaw,8f*sin(end*5f))
                    sledTrail.forEachIndexed { i,e ->
                        val a=u-i*.005f
                        if(a>=0f)e.particle(shortSleighAt(home,a),appear*sweep*(2.6f-i*.11f)) else e.park()
                    }
                }else{
                    val flightTime=end*15f/flightEnd
                    val fly=sleighAt(home,flightTime)
                    val sweep=1f-ease((end-(flightEnd-1.05f))/1.05f)
                    val lead=fly+offset(.42f,.015f+.032f*sin(7f*end),.085f,baseYaw)
                    val appear=ease(end/.45f)
                    sled.pose(fly,.34f*appear*sweep,deg+5f+25f*sin(end*.59f),6f*sin(end*3f))
                    leadDeer.pose(lead,.285f*appear*sweep,deg+69f,8f*sin(end*5f))
                    sledTrail.forEachIndexed { i,e ->
                        val a=flightTime-i*.034f
                        if(a>=0f)e.particle(sleighAt(home,a),appear*sweep*(2.6f-i*.11f)) else e.park()
                    }
                }
            }else {sled.hide();leadDeer.hide();sledTrail.forEach{it.park()}}
            val burst=t-leapAt
            if(burst in 0f..2.9f){
                val sizeFx=ease(burst/.71f)*(1-ease((burst-1.8f)/1.1f))
                twinDust.pose(home+offset(-.57f,.31f,-1.4f,baseYaw),sizeFx,deg,burst*21f)
                nova.pose(home+offset(.61f,.23f,-1.32f,baseYaw),.94f*sizeFx,deg,-burst*24f)
            }else if(revealed<0f || pop>0f){twinDust.hide();nova.hide()}
        }
        if(shortTake && song in 0f..2.6f && end<giftAt){
            val whalePulse=ease(song/.25f)*(1f-ease((song-.5f)/2.1f))
            bloom.pose(body+offset(0f,.04f,.12f,heading),.28f*whalePulse,yaw*57.29578f,pitch=90f)
        }else if(shortTake && end<giftAt) bloom.hide()
        val halfH=PeaceConfig.SNOW_FIELD_HEIGHT*.5f
        if(shortTake){
            bokehOrbs.forEachIndexed { i,b ->
                val a=TAU*i/bokehOrbs.size+t*.09f
                val dist=if(i%3==0) .62f+.28f*sin(i*1.7f) else 1.45f+.95f*((i%5)/4f)
                val bx=dist*sin(a)+.12f*sin(t*.5f+i)
                val bz=-dist*cos(a)
                val by=.45f-.90f*((i*.3819f+t*.035f)%1f)
                val bp=eye+offset(bx,by,bz)
                if(Vector3.distance(bp,eye)<.38f) b.park()
                else b.billboard(bp,(.65f+.55f*sin(t*1.6f+i))*(.5f+.5f*sky))
            }
        }else bokehOrbs.forEach { it.park() }
        dust.forEachIndexed { i,e ->
            val fx=((i*0.618034f)%1f)-.5f
            val fz=((i*0.381966f)%1f)-.5f
            val fy=((i*0.754878f+t*.047f)%1f)
            val px=fx*PeaceConfig.SNOW_FIELD_WIDTH+.08f*sin(t*.7f+i)
            val pz=fz*PeaceConfig.SNOW_FIELD_DEPTH+.08f*cos(t*.6f+i)
            val py=halfH-PeaceConfig.SNOW_FIELD_HEIGHT*fy
            val p=eye+offset(px,py,pz)
            if(Vector3.distance(p,eye)<.26f){e.park();return@forEachIndexed}
            val fg=if(pz in -0.95f.. -0.25f) 1.32f else 1f
            e.billboard(p,(.40f+sky*(1.12f+.44f*sin(t*2+i)))*fg)
        }
        val waveAge=t-treeWaveTime
        val waveActive=shortTake && waveAge in 0f..2.2f
        flakes.forEachIndexed { i,e ->
            if((end<0f && !waveActive) || (!shortTake && i>=10+4*caughtCount*(1f-quiet))){e.park();return@forEachIndexed}
            if(end<0f && waveActive){
                val wu=(waveAge/2.2f+i*.03f)%1f
                val wfade=1f-ease((waveAge-1.3f)/.9f)
                val wx=.18f*sin(i*3.7f)+.06f*sin(t*3f+i)
                val wz=.18f*cos(i*2.9f)
                val wy=.24f-wu*(.55f*treeWaveSpeed)
                val wp=whalePoint(-.055f,.18f,0f)+offset(wx,wy,wz)
                e.billboard(wp,wfade*(1.05f+.35f*cos(t+i)))
                return@forEachIndexed
            }
            val fx=((i*0.414214f)%1f)-.5f
            val fz=((i*0.732051f)%1f)-.5f
            val fy=((i*0.618034f+(end-.65f*max(0f,pop-4.2f))*.069f)%1f)
            val px=fx*PeaceConfig.SNOW_FIELD_WIDTH+.10f*sin(t*.9f+i)
            val pz=fz*PeaceConfig.SNOW_FIELD_DEPTH+.06f*cos(t*.8f+i)
            val py=halfH-PeaceConfig.SNOW_FIELD_HEIGHT*fy
            val p=eye+offset(px,py,pz)
            if(Vector3.distance(p,eye)<.26f){e.park();return@forEachIndexed}
            val fg=if(i%3==0) 1.55f else .65f
            e.billboard(p,sky*(.95f+.36f*cos(t+i))*fg)
        }
        if(shortTake) crystals.forEach { it.hide() }
        else crystals.forEachIndexed { i,e ->
            if(pulse<.84f && i<9){
                val a=i*2.4f
                val r=.075f+.55f*pulse
                e.pose(mouth+offset(r*cos(a),r*sin(a)-.27f*pulse*pulse,.09f*sin(2f*a)),.021f*(1-ease(pulse/.84f)),deg,t*92f)
            }else if(end<0f)e.hide() else {
                val u=(i*.618f+(end-.7f*max(0f,pop-4.2f))*.089f)%1f
                val x=1.53f*sin(4.25f*i)+.095f*sin(t*.86f+i)
                val p=home+offset(x,1.23f-2.4f*u,-.91f-.18f*(i%7),baseYaw)
                e.pose(p,.001f+sky*(.013f+.006f*(i%4))*sin(u*3.14159f),deg+24f*sin(t+i),t*19f+i*37f)
            }
        }
        if(shortTake){
            if(end>=giftAt)renderWishCloud(t,end-giftAt,mouth,pinch,body,heading)
        }else if(end>=giftAt && pop<5.6f){
            val u=ease((end-giftAt)/1.22f)
            if(rewardOrigin==null)rewardOrigin=mouth
            val ball=Vector3.lerp(rewardOrigin!!,eye+offset(0f,-.076f,-.57f),u)+Vector3.UP*(.105f*sin(u*3.14159f)+.009f*sin(t*3f))
            if(revealed<0f){
                val rare=caughtCount>=5
                val gift=if(rare)prism else orb
                val radius=.001f+.069f*ease((end-giftAt)/.48f)
                gift.pose(ball,radius,yaw*57.29578f+end*46f)
                bloom.pose(ball,.125f+.015f*sin(t*5f),yaw*57.29578f,pitch=90f)
                if(rare)meteors.forEachIndexed { i,e ->
                    val a=i*2.4f+t*2f
                    val r=.092f+.038f*sin(t*3f+i)
                    e.particle(ball+offset(r*cos(a),r*sin(a),.04f*sin(2*a)),u*(.6f+.28f*cos(i+t*4f)))
                }
                if(u>.83f && touches(ball,pinch,.17f)){
                    revealed=t
                    showWish()
                    cue(3)
                    haptic(140,230)
                }
            }else{
                orb.hide();prism.hide();bloom.hide()
                val rise=ease((pop-.23f)/.42f)*(1f-ease((pop-4.6f)/.9f))
                val where=eye+offset(0f,-.226f+.006f*sin(2.7f*pop),-.76f)
                wishes[wishIndex].pose(where,.001f+rise*(1f+.012f*sin(3f*pop)),yaw*57.29578f,pitch=17f)
                meteors.forEachIndexed { i,e ->
                    val u=(pop*.37f+.618034f*i)%1f
                    val side=if(i%2==0)1f else -1f
                    val x=side*(.195f+.14f*abs(sin(i*7f+u)))
                    val y=.33f*u-.15f
                    val sweep=(pop-.25f)*.85f-.25f
                    val glint=if(i<6 && sweep in -.21f.. .21f)1f else 0f
                    val point=if(glint>0f)offset(sweep-i*.005f,.054f-.009f*i,.04f)
                        else offset(x*rise,y,.065f*sin(i+pop)+.30f*y)
                    e.particle(where+point,rise*sin(u*3.14159f)*(.33f+.34f*abs(sin(t*5+i)))+.55f*glint)
                }
                // Burst at the orb, clear the lettering before its rise completes.
                if(pop<.39f)nova.pose(eye+offset(0f,-.044f,-.65f),
                    .13f*ease(pop/.12f)*(1-ease((pop-.12f)/.27f)),deg,pop*46) else nova.hide()
            }
        }else if(pop>=5.6f && wishIndex>=0){
            wishes[wishIndex].hide()
            meteors.forEach{it.park()}
            wishIndex=-1
            Log.i(TAG,"MusicBox linger caught=$caughtCount")
        }
        if(shortTake)renderContacts(t)
    }
    fun tick() {
        track()
        val t=now
        val h=head.latestData?.hmdPose?:return
        eye=h.position
        val v=h.rotation.rotateVector(Vector3(0f,0f,-1f))
        if(abs(v.z)+abs(v.x)>.12f)yaw=atan2(-v.x,-v.z)
        val key=previewEvents.poll()?:0
        if(key==4 && musicBox && opened<0f){
            shortTake=true
            Log.i(TAG,"MusicBox short take armed")
        }else if(key in 1..3 && !musicBox)preview(key,t)
        if(center==null || opened<0f){
            center=eye
            if(starts.all{it==null})baseYaw=yaw
        }
        val home=center!!
        val facing=Vector3.dot(v,(home+offset(0f,-.044f,-.67f,baseYaw)-eye).normalize())>.966f
        val data=if(active)hands.latestData else null
        val pinch=listOf(data?.leftPinch,data?.rightPinch)
        if(opened<0f && !ready){
            if(!facing)focus=-1f else if(focus<0f)focus=t
            if(focus>=0f && t-focus>=2.45f)ready=true
        }
        val fill=if(ready)1f else if(focus<0f)0f else ((t-focus)/2.45f).coerceIn(0f,1f)
        var spread=0f
        var caught=0
        if(opened<0f && ready && previewPull<0f){
            if(shortTake){
                val giftCenter=home+offset(0f,-.04f+PeaceConfig.SCENE_HEIGHT_OFFSET,-.67f+PeaceConfig.SCENE_DISTANCE_OFFSET,baseYaw)
                for(hand in pinch){
                    val fp=hand?.pinchPose?.position ?: continue
                    if(rayContact(giftCenter,fp,.21f)!=null){
                        contactEffect(0,giftCenter,t)
                        openGift(t)
                        Log.i(TAG,"Gift touched to open")
                        break
                    }
                }
            }
            for(i in 0..1){
                val hand=pinch[i]
                val side=2*i-1
                val handle=home+offset(.082f*side,.062f,-.54f,baseYaw)
                if(hand==null || hand.pinchValue<.32f)starts[i]=null
                else if(starts[i]==null && hand.pinchValue>.66f && Vector3.distance(handle,hand.pinchPose.position)<=RING_RADIUS)starts[i]=hand.pinchPose.position
                val origin=starts[i]
                if(origin!=null && hand!=null){
                    caught++
                    spread+=max(0f,side*Vector3.dot(hand.pinchPose.position-origin,offset(1f,0f,0f,baseYaw)))
                }
            }
        }
        pull=when{
            previewPull>=0f -> ease((t-previewPull)/.48f)
            caught==2 -> (spread/.119f).coerceIn(0f,1f)
            else -> 0f
        }
        proxies.forEachIndexed { i,e ->
            val hand=pinch[i/2]
            if(!musicBox || hand==null || (hand.pinchValue>.5f)!=(i%2==1) ||
                Vector3.distance(hand.pinchPose.position,eye)>1.2f)e.hide()
            else e.pose(hand.pinchPose.position,.65f,yaw*57.29578f,if(i<2)-7f else 7f)
        }
        if(opened<0f && pull>=1f){
            Log.i(TAG,"Ribbon pulled spread=$spread")
            openGift(t)
        }
        if(opened<0f || t-opened<3.21f)highlights.forEach { it.hide() }
        teach.forEach { it.hide() }
        if(finale<0f)dots.forEach { it.hide() }
        if(opened<0f){
            val loop=(t-focus-2.45f)%2.5f
            val demo=ease((loop-.6f)/1.05f)*(1-ease((loop-1.95f)/.5f))
            if(!ready){
                dots.forEachIndexed { j,e ->
                    val q=TAU*j/dots.size
                    e.pose(home+offset(.264f*sin(q),.264f*cos(q)-.035f,-.893f,baseYaw),if(j<=fill*dots.size)1.48f else .36f)
                }
            } else for(i in 0..1){
                val side=2*i-1
                val p=home+offset(.082f*side,.062f,-.54f,baseYaw)
                val hand=pinch[i]?.pinchPose?.position
                val near=previewPull>=0f || starts[i]!=null || (hand!=null && Vector3.distance(hand,p)<RING_RADIUS+.035f)
                val handle=when{
                    previewPull>=0f -> p+offset(side*.105f*pull,0f,0f,baseYaw)
                    starts[i]!=null && hand!=null -> hand
                    else -> p
                }
                val end=if(near)handle else p+offset(side*.132f*demo,0f,0f,baseYaw)
                highlight(i,handle,near,.079f)
                if(!musicBox)teach[i].pose(end,.75f,baseYaw*57.29578f)
                if(!musicBox)for(j in 0..19){
                    val r=j/19f
                    dots[20*i+j].pose(Vector3.lerp(p,end,r)+Vector3.UP*(.008f*sin(r*3.14f)),if(j==19)1.63f else .62f)
                }
                rings[i].pose(handle,RING_SCALE*(if(near)1.1f else 1f),baseYaw*57.29578f,side*t*42)
            }
        }
        if(t-lastCheck>3f && t<130f){
            lastCheck=t
            Log.i(TAG,"Swim time="+swimController?.getTime());sound?.let { Log.i(TAG,"Music playing=${it.isPlaying} at=${it.currentPosition}") }
        }
        val ageBox=if(opened<0f)-1f else t-opened
        val emergeEnd=if(shortTake) 3.70f else 3.21f
        if(!musicBox || ageBox<emergeEnd)toys(t,home,ageBox)
        val emerge=if(shortTake) ease((ageBox-1.05f)/2.65f) else ease((ageBox-.63f)/2.58f)
        keyLight.pose(home)
        if(shortTake){
            // ~3200K warm amber from front-upper-right so camera-facing 3D surfaces pop with key & specular light.
            keyLight.components.set(DirectionalLightComponent(Color4(1f,.84f,.64f,1f),1350f,true))
            keyLight.components[TransformComponent::class.java]?.setEulerAngles(
                EulerAngles(-32f,baseYaw*57.29578f-142f,0f))
        }else{
            keyLight.components[TransformComponent::class.java]?.setEulerAngles(
                EulerAngles(-47f,baseYaw*57.29578f-32f,0f))
        }
        if(ageBox<emergeEnd){
            val leap=sin(emerge*3.14159f)
            if(musicBox){
                val power=ease(ageBox/.42f)*(1-ease((ageBox-1.55f)/1.54f))
                meteors.forEachIndexed { i,e ->
                    if(power<.01f){e.park();return@forEachIndexed}
                    val u=(ageBox*.75f+i*.618f)%1f
                    val a=i*1.749f+u*4.7f-ageBox*2.1f
                    val r=.032f+.165f*u*u+.024f*sin(i*11f)
                    e.particle(home+offset(r*cos(a),-.23f+.71f*u,.12f*sin(a)-.762f,baseYaw),
                        power*(.17f+.66f*sin(u*3.14159f)))
                }
            }
            val targetY=if(shortTake) -.049f+PeaceConfig.WHALE_ELEVATION_OFFSET+PeaceConfig.SCENE_HEIGHT_OFFSET else -.049f
            val location=if(musicBox)home+offset((.075f+.073f*sin(ageBox*.88f))*emerge,
                -.22f+(.22f+targetY)*emerge+.22f*leap+.037f*sin(ageBox*1.67f)*emerge,-.67f+(-.69f+PeaceConfig.SCENE_DISTANCE_OFFSET)*emerge,baseYaw)
                else home+offset(.235f*sin(t*1.25f)*emerge,-.22f+.267f*emerge+.22f*leap+.078f*sin(t*1.76f)*emerge,-.67f-(.71f+.095f*cos(t*1.3f))*emerge,baseYaw)
            val degree=baseYaw*57.29578f
            if(musicBox){
                // Smooth 0 -> 1.28x emergence from gift stardust burst (no 0-frame pop).
                val burstScale=if(shortTake) (1.28f*emerge+.16f*leap)*ease((ageBox-1.05f)/.38f)
                    else (1.22f+.05f*cos(ageBox*1.22f))*emerge+.29f*leap
                if(shortTake && emerge<=.01f) island.hide()
                else island.pose(location,max(.001f,burstScale),
                    degree+(if(shortTake) 15f else 0f)+9.17f*sin(ageBox*1.27f)*emerge,15f*leap+4f*cos(ageBox*1.64f)*emerge)
                if(shortTake && emerge>=.12f){
                    val unfurl=ease((emerge-.12f)/.55f)
                    val flap=22f*sin(t*1.65f)
                    wingL.pose(Vector3(-.04f,.18f,-.26f),max(.001f,1.45f*unfurl),tilt=-flap)
                    wingR.pose(Vector3(-.04f,.18f,.26f),max(.001f,1.45f*unfurl),tilt=flap)
                }else{wingL.hide();wingR.hide()}
            }
            else{
                wingL.hide();wingR.hide()
                island.pose(location,max(.001f,(1.26f+.142f*sin(t*1.3f))*emerge+.29f*leap),degree+18f*sin(t*.9f)*emerge,15f*leap+6f*cos(t*1.76f)*emerge)
            }
            snow.hide(); warmSnow.hide(); houseDoor.hide(); houseInterior.hide(); sofaShadowCatcher.hide(); causticsDecal.first.hide(); bokehOrbs.forEach { it.park() }
            confetti.forEachIndexed { i,e ->
                val u=i/confetti.size.toFloat()
                val grow=ease(ageBox/.8f)*(1f-ease((ageBox-1.7f)/.9f))
                if(musicBox || ageBox<0f || grow<=.01f){e.park();return@forEachIndexed}
                val ang=u*14f-t*5f
                val r=.09f+.06f*u
                e.particle(home+offset(r*cos(ang),-.1f+1.3f*u*ease(ageBox/.9f),-.67f+r*sin(ang),baseYaw),2.4f*sin(u*3.14159f)*grow+.001f)
            }
            aurora.forEach { it.park() }
            if(!musicBox)meteors.forEach { it.park() }
            flakes.forEach { it.park() }
            shock.hide()
            cabinGlow.hide()
            sledTrail.forEach { it.hide() }
            cabinShadow.hide()
            deerShadow.hide()
            whaleMist.forEach { it.hide() }
            whaleRipple.first.hide()
            treeStar.hide()
            treeCrown.hide()
            orbGlows.forEach { (ge,_) -> ge.hide() }
            shortWish.hide()
            chimney.forEach { it.hide() }
            bloom.hide()
            bonusStar.hide()
            bonusPins.forEach { it.hide() }
            pineShadow.hide()
            house.hide()
            deer.hide()
            tree.hide()
            sled.hide()
            plume.hide()
            players.forEachIndexed { i,g ->
                g.star.hide()
                if(!ready || opened>=0f)rings[i].hide()
                g.clearHand()
                g.sparks.forEach { it.hide() }
            }
            if(shortTake)dial.hide()
            else dial.pose(home+offset(0f,.115f,-2.86f,baseYaw),.97f,degree,5f*sin(.6f*t))
            wishSign.hide()
            val pulse=ease((ageBox-.16f)/1.85f)
            val glow=ease(ageBox/.5f)*(1f-ease((ageBox-1.32f)/1.42f))
            if(musicBox && glow>.01f){
                twinDust.pose(home+offset(0f,-.14f+.20f*ageBox,-.83f,baseYaw),.39f*glow,degree,ageBox*24f)
                highlights.forEachIndexed { i,e ->
                    val phase=ageBox*3.1f+i*3.14159f
                    e.pose(home+offset(.092f*sin(phase),-.17f+.26f*ageBox+.074f*cos(phase),-.78f,baseYaw),
                        glow*(.088f+.035f*sin(phase)),degree,pitch=90f)
                }
            }else twinDust.hide()
            nova.hide()
            dust.forEachIndexed { i,e ->
                val q=i*2.39996f+t*.6f
                val r=.24f+.013f*(i%17)+pulse*.64f
                e.particle(home+offset(r*cos(q),r*sin(q)-.3f*pulse,.16f*sin(q*3f)-1.11f,baseYaw),.18f+.32f*abs(sin(t*2+i))+.38f*sin(pulse*3.14159f))
            }
            if(ageBox<0f && !musicBox){
                label(when{
                    !active->"请允许手部追踪"
                    !ready->"①    面向礼盒，等光环亮满"
                    caught==2->"向两边拉开    ←      →"
                    caught==1->"另一只手也捏住金环"
                    else->"②    双手捏住金环，向外拉"
                })
                board.pose(eye+offset(0f,.74f,-1.47f),.86f,yaw*57.29578f)
            }else board.hide()
            return
        }
        if(musicBox){
            musicScene(t,home,pinch)
            return
        }
        val elapsed=if(begin<0)0f else t-begin
        if(begin>=0f && !ended)roundTicks++
        if(elapsed>=ROUND && !ended) {
            Log.i(TAG,"Scene updates per second=${roundTicks/elapsed}")
            ended=true
            players.forEach { it.held=false;it.closed=false }
            burst=target;hit=t;twinHit=t;strength=4f
            auroraUntil=t+7f;stormUntil=t+6f
            sfx(chimes.lastIndex,t);haptic(200,255)
        }
        val swim=t
        val lap=floor(elapsed/15f).toInt()
        val part=elapsed%15f
        val orbit=if(begin<0||ended||lap>=2||t-previewHit<1.5f)0f else ease((part-9.4f)/5.55f)
        if(begin>=0 && !ended && lap!=lastLap && lastLap!=lap+10) {
            lastLap=lap
            Log.i(TAG,"Lap $lap")
        }
        orbiting=orbit in .08f.. .92f

        val angle=baseYaw+orbit*TAU
        val radius=1.38f+.095f*cos(swim*1.3f)
        val finish=ease((elapsed-ROUND)/1.8f)
        val x=.235f*sin(swim*1.25f)*(1-finish)
        val y=.047f+.078f*sin(swim*1.76f)+.43f*sin(orbit*3.14159f)-.22f*finish+.5f*sin(ease((elapsed-(ROUND-5f))/5f)*3.14159f)*(1f-finish)
        val body=eye+offset(x,y,-radius,angle)
        if(orbit>.47f && orbit<.53f && lastLap==lap) {
            Log.i(TAG,"Behind lap=$lap offset=${body-center!!}")
            lastLap=lap+10
        }
        val scale=1.26f+.142f*sin(swim*1.3f)+.14f*finish
        val heading=angle+.314f*sin(swim*.9f)
        val bank=6f*cos(swim*1.76f)
        val roll=bank*TAU/360f
        target=body+offset((-.39f*cos(roll)+.077f*sin(roll))*scale,
            (-.077f*cos(roll)-.39f*sin(roll))*scale,.09f*scale,heading)
        if(key==2 || key==3){
            play(t)
            if(key==2){
                if(unlock[1]<0f)unlock[1]=t-.74f
                unlock[2]=t-.74f
            }
            repeat(if(key==3)2 else 1){award(t,key==3,false)}
        }
        island.pose(body,scale*(1f+(if(t-hit<.7f).035f*strength.coerceAtMost(3f)*exp(-7f*(t-hit))*cos(24f*(t-hit)) else 0f)),angle*57.29578f+18f*sin(swim*.9f),6f*cos(swim*1.76f))
        snow.pose(Vector3.ZERO,max(.001f,growth(1,t)))
        // Follow the snow bank slope y = .044 - .285*x, just above its crest.
        pineShadow.pose(Vector3(-.055f,.067f,0f),max(.001f,.085f*growth(1,t)),0f,-15.9f)
        cabinShadow.pose(Vector3(-.214f,.112f,.01f),max(.001f,.095f*growth(2,t)),0f,-15.9f)
        tree.pose(Vector3(-.055f,.058f,0f),max(.001f,.372f*growth(1,t)))
        house.pose(Vector3(-.214f,.097f,.015f),max(.001f,.21f*growth(2,t)),20f)
        deer.pose(Vector3(.125f,.007f+.008f*abs(sin(4*t)),0f),max(.001f,.19f*growth(1,t)),12f)
        val glow=growth(2,t)
        if(glow>0f)cabinGlow.pose(Vector3(-.214f,.135f,.096f),
            glow*(.066f+(if(feeds>=3).035f else 0f)+.085f*(1-ease((t-hit)/.85f))),pitch=90f)
        else cabinGlow.hide()
        winterLights(t,body,angle)
        val lit=((feeds-3f)/3f).coerceIn(0f,1f)
        treeLights.forEachIndexed { i,e ->
            val u=i/28f
            val r=.42f*(1-u)+.05f
            val on=u<lit || lit>=1f
            e.pose(Vector3(r*cos(25*u),.12f+.8f*u,r*sin(25*u)),if(on)3.5f*(1f+.35f*sin(t*4f+i*1.7f)) else .001f)
        }
        if(lit>=1f)treeStar.pose(Vector3(-.055f,.43f,0f),(.07f+.015f*sin(t*5f))*growth(1,t),pitch=90f) else treeStar.hide()
        // GLB stack cap (.29,.90,-.36), transformed by the model root and house yaw.
        val cap=Vector3(-.214f,.097f,.015f)+offset(.161f,1f,-.20f,20f*TAU/360f)*(.21f*glow)
        chimney.forEachIndexed { j,e ->
            if(feeds<3 || glow<=0f){e.hide();return@forEachIndexed}
            val ph=(t*.68f+j.toFloat()/chimney.size)%1f
            val wind=ph*(.046f+.019f*sin(2f*t-4f*ph))
            e.pose(cap+Vector3(wind,.116f*ph,.012f*ph),(.016f+.032f*ph)*(1f-ease((ph-.58f)/.42f)),
                yaw*57.29578f-angle*57.29578f,ph*55f,pitch=90f)
        }

        input(0,players[0],data?.leftPinch,data?.left,t,elapsed)
        input(1,players[1],data?.rightPinch,data?.right,t,elapsed)
        val lapNow=floor(elapsed/15f).toInt()
        if(begin>=0f && !ended && lapNow>=1){
            if(!bonusOn && !bonusFlying && t-bonusAt>7f){
                bonusOn=true;bonusAt=t
                bonusPos=eye+offset(((bonusN%2)*2-1)*.127f,.079f,-.56f)
                bonusN++
            }
            if(bonusOn && t-bonusAt>4.5f)bonusOn=false
        } else if(!bonusFlying)bonusOn=false
        val bp=bonusPos+offset(.014f*sin(t*2f),.018f*cos(t*1.7f),0f)
        if(bonusOn){
            for(i in 0..1){
                val hp=pinch[i]?.pinchPose?.position
                if(hp!=null && Vector3.distance(hp,eye)<1.35f && Vector3.distance(hp,bp)<.072f){
                    bonusOn=false;bonusFlying=true;bonusFrom=bp;bonusLaunch=t
                    haptic(60,200)
                    sfx(7,t)
                    break
                }
            }
        }
        if(bonusFlying && t-bonusLaunch>=FLIGHT){
            bonusFlying=false
            Log.i(TAG,"Aurora star hit #$bonusN")
            award(t,false,true)
            award(t,false,true)
            text="极光星 双倍  ×$combo"
            auroraUntil=t+8f
            strength+=1f
            sfx(chimes.lastIndex,t)
        }
        if(bonusOn || bonusFlying){
            val bu=if(bonusFlying)ease((t-bonusLaunch)/FLIGHT) else 0f
            val bpos=if(bonusFlying)arc(bonusFrom,bu) else bp
            bonusStar.pose(bpos,.05f*(1f-.6f*bu),yaw*57.29578f+t*40f,sin(t*3f)*18f)
            bonusPins.forEachIndexed { j,e ->
                val ang=t*6f+j*.45f
                val rad=(.049f+.006f*sin(t*4f+j))*(1f-.6f*bu)
                e.pose(bpos+offset(rad*cos(ang),rad*sin(ang),0f),1.9f*(1f-j/19f)*(1f-.7f*bu))
            }
        } else {
            bonusStar.hide()
            bonusPins.forEach { it.hide() }
        }
        val holder=players.firstOrNull{it.held}
        if(holder!=null && !orbiting){
            for(i in 1..22){
                val u=i/23f
                dots[i].pose(arc(holder.last,u),(.47f+.28f*u)*(1+.33f*sin(24*u-t*9)))
            }
        } else if(!ended && feeds==0 && !players.any{it.flying}){
            val u=(ageBox-3.21f)%3.05f
            val lift=ease((u-1.1f)/1.04f)
            val approach=1-ease(u/.85f)+ease((u-2.52f)/.51f)
            val s=eye+offset(.089f,-.085f,-.53f)
            val dest=s+offset(.071f*approach-.046f*lift,.147f*lift-.05f*approach,.023f)
            teach[1].pose(dest,.8f*(1-ease((u-2.3f)/.66f))+.001f,yaw*57.29578f)
            for(i in 0..13)dots[i].pose(s+offset(-.046f*i/13,.147f*i/13,.015f),.35f+.28f*sin(i*.45f-5*t))
        } else if(orbiting){
            val side=if(Vector3.dot(target-eye,offset(1f,0f,0f))>0)1 else -1
            for(i in 0..21)dots[i].pose(eye+offset(side*(.51f-.009f*i+.024f*sin(t*6)),.035f+.02f*sin(i*.17f),-.89f),1.4f-i*.057f)
        }
        val hint=when {
            !active -> "请在应用权限中允许手部追踪"
            holder!=null && feeds==0 -> "④    沿光点抬手，再松开"
            feeds==0 && !ended && !players.any{it.flying} -> "③    拇指和食指捏住金星"
            ended -> "本局 $score    最佳 ${max(best,score)}    投喂 $feeds    愿望 $questTotal"
            t-questDone<1.8f -> questText
            t-hit<1.15f && hit==previewHit && hit!=twinHit -> "雪屋亮灯   $score 分"
            t-hit<1.15f && (hit==twinHit || previewRound) -> "$text    $score 分"
            t-hit<1.15f && combo>0 && feeds in 1..5 -> listOf("","松林与驯鹿","雪屋亮灯","午夜列车","发条伙伴","飞天雪橇")[feeds]+"    ✦    $score 分"
            t-hit<1.15f -> "$text    $score 分"
            bonusOn -> "极光星出现   ·   伸手触碰"
            players.all{it.held} -> "双星合击    ↑    同时松手"
            orbiting -> "星鲸正在绕场   ·   继续投喂"
            lap>=1 && part<2.5f -> "第 ${lap+1} 波  ·  轻抬松手即可投喂"
            else -> {
                val q=quests[questIdx%quests.size]
                "第 ${1+lap} 波  ${ceil(ROUND-elapsed).toInt()} 秒  $score 分  ✦ ${if(lap>=2)"挥手扫起星河" else q.name+" $questProg/${q.goal}"}"+(if(combo>1 && t-hit<COMBO_WINDOW)"  ×$combo" else "")
            }
        }
        label(hint)
        board.pose(eye+offset(0f,.66f,-1.176f),.72f,yaw*57.29578f)
        dial.pose(center!!+offset(0f,.115f,-2.86f,baseYaw),.97f+.028f*sin(t*2),baseYaw*57.29578f,5f*sin(.6f*t))
        plume.pose(body+offset(.478f*scale,(.033f+.0084f*bank)*scale,-.218f*scale,heading),.91f,heading*57.29578f+9f*sin(t),bank+6f*sin(t*2))
        val age=t-hit
        val twin=hit==twinHit
        val origin=Vector3.lerp(eye,burst,.68f)
        spray(nova,origin,age,26f)
        val count=min(confetti.size,(14+strength*13f).toInt())
        confetti.forEachIndexed { i,e ->
            if(age<0f || age>1.5f || i>=count){e.park();return@forEachIndexed}
            val a=i*2.39996f
            val yy=1f-2f*(i+.5f)/confetti.size
            val r=sqrt(max(0f,1f-yy*yy))
            val sp=.2f*strength.coerceAtMost(3.2f)*(.55f+.45f*((i*5)%7)/6f)
            val pos=burst+offset(r*cos(a)*sp*age,yy*sp*age-.45f*age*age,r*sin(a)*sp*age*.6f)
            val s=(1.1f+(i%4)*.35f)*(1f-ease(age/1.5f))*(.8f+.2f*sin(t*30f+i))
            if(dustRoom(pos)<.025f || s<.05f)e.park() else e.particle(pos,s)
        }
        if(age in 0f..0.6f){
            val u=age/.6f
            val size=(.12f+.05f*strength.coerceAtMost(3.2f))*ease(u)*(1f-.5f*ease((u-.6f)/.4f))
            val room=dustRoom(burst)
            if(size<.01f || room<.03f)shock.hide() else shock.pose(burst,min(size,room),yaw*57.29578f)
        }else shock.hide()
        val bl=exp(-5f*age.coerceAtLeast(0f))
        val bs=min((.1f+.14f*strength.coerceAtMost(3.5f))*bl,dustRoom(burst))
        if(age<0f || age>1.2f || bs<.01f)bloom.hide() else bloom.pose(burst+offset(0f,0f,.02f),bs,yaw*57.29578f,pitch=90f)
        if(twin)spray(twinDust,origin+offset(.114f,-.031f,.008f),age-.14f,-57f)
        val aur=min(ease((auroraUntil-t)/1f),ease((t-(auroraUntil-7f))/.8f))
        aurora.forEachIndexed { i,e ->
            if(aur<=.01f){e.park();return@forEachIndexed}
            val band=i/BAND_SIZE
            val k=(i%BAND_SIZE).toFloat()/(BAND_SIZE-1)
            val x=-1.7f+3.4f*k
            val p=home+offset(x,.52f+.1f*band+.17f*sin(x*1.7f+t*.9f+band*2.1f),-2.3f-.25f*band+.2f*cos(x*1.1f-t*.6f),baseYaw)
            if(dustRoom(p)<.02f)e.park()
            else e.particle(p,aur*(2.2f+1.4f*sin(k*3.14159f))*(.75f+.25f*sin(t*3f+i)))
        }
        val storm=if(t<stormUntil)ease((stormUntil-t)/.8f) else 0f
        meteors.forEachIndexed { i,e ->
            val m=i/6
            val k=i%6
            val ph=((t*.7f+m*.173f+(m%3)*.31f)%1f)-k*.022f
            if(storm<=.01f || ph<0f){e.park();return@forEachIndexed}
            val p=home+offset(-1.5f+3f*((m*.37f)%1f)+1f*(1f-2f*ph),.75f-1.1f*ph,-2.4f,baseYaw)
            if(dustRoom(p)<.02f)e.park() else e.particle(p,(2.6f-k*.35f)*storm)
        }
        val flakeN=16+2*combo.coerceAtMost(COMBO_MAX)+(if(t<auroraUntil)6 else 0)
        flakes.forEachIndexed { i,e ->
            val ph=(t*.11f+i*.618f)%1f
            val p=home+Vector3(sin(i*4.1f)*1.5f+.05f*sin(t+i),1.5f-2.2f*ph,-.8f-cos(i*2.3f)*1.3f)
            if(i>=flakeN || dustRoom(p)<.03f)e.park() else e.particle(p,1.4f+.3f*(i%3))
        }
        if(!twin)twinDust.hide()
        dust.forEachIndexed { i,e ->
            if(i>=TRAIL_SIZE){
                val p=i*2.4f
                val distance=1.3f+(i%16)*.14f
                val drift=.055f*sin(t*1.2f+p)
                val point=center!!+Vector3(sin(p)*distance+drift,1.35f-2.7f*((t*.097f+i*.618f)%1f),cos(p)*distance)
                if(dustRoom(point)<.025f)e.park() else e.particle(point,.4f+.07f*(i%4))
            } else {
                val q=i.toFloat()/TRAIL_SIZE*TAU
                val a=q+t*2.1f
                val trail=body+offset(.69f*cos(q),.12f*sin(a*2)-.12f,.44f*sin(q),angle)
                if(i<24 && finish==0f && players.any{it.held}) {
                    val r=.123f+.013f*sin(t*7)
                    val point=target+offset(r*cos(q*TRAIL_SIZE/24),r*sin(q*TRAIL_SIZE/24),.21f,angle)
                    if(dustRoom(point)<.025f)e.park() else e.particle(point,.68f)
                    return@forEachIndexed
                }
                val heart=if(finish==0f)trail else center!!+offset(.52f*sin(q)*sin(q)*sin(q),.41f+.031f*(13*cos(q)-5*cos(2*q)-2*cos(3*q)-cos(4*q)),-1.8f,baseYaw)
                val point=Vector3.lerp(trail,heart,finish)
                if(dustRoom(point)<.025f)e.park()
                else e.particle(point,.33f+.16f*sin(i*37f+4*t)+.55f*finish)
            }
        }
        if(elapsed>ROUND+5f) {
            if(!previewRound){
                best=max(best,score)
                context.getSharedPreferences("whale",0).edit().putInt("best",best).apply()
            }
            previewRound=false
            Log.i(TAG,"Round over feeds=$feeds score=$score")
            sound?.release()
            sound=null
            ready=false
            starts.fill(null)
            focus=-1f
            opened=-1f
            musicBox=true
            unlock.fill(-1f)
            feeds=0
            begin=-1f
            ended=false
            center=eye
            baseYaw=yaw
        }
    }
    fun dispose() {
        sound?.release()
        cues.forEach{it.release()}
        cues.clear()
        whistle?.release()
        whistle=null
        live.forEach { runCatching { it.first.release() } }
        live.clear()
        if(active) hands.stop()
        head.stop()
        roots.forEach { runCatching { it.destroy(true) } }
        parked.clear()
        roots.clear()
    }
}
