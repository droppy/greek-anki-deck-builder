# Put the NEW (never-studied) cards of "Kids Math (Levels 1,2)" in a 2nd-grade order:
# every next-up level mixed through the queue, each one easy -> hard.
#
# Only the queue position of cards Anki has never shown is changed. Studied cards,
# their intervals, history and suspensions are not touched.
#
# Run AFTER importing kids_math_updated.apkg. In Anki press Ctrl+Shift+; (Debug
# Console), paste this line, then press Ctrl+Enter:
#   exec(open(r"Z:\!src\greek-anki\anki_reorder_kids_math.py", encoding="utf-8").read())
from aqt import mw

DECK = "Kids Math (Levels 1,2)"
ORDER = """
D$*W;-l/S* j3mC<]`NJ$ Cu{]z+t/C/ lpkN!dN[:i U|f<{SVe~ C1:ir7q_x` r2?UfU0S$% xSx1C|]i},
Cv#h<SNJT9 D4mG;h.4E/ y?#llyL&c2 MlOODk_b@v j`2{wUK.=D P&Fb?/g~6| v3$o[s]K+> hCu$Ti*;oo
ewgBOB)3G. D;C5A>^t@u H]K3qj$DU_ NndS6O,_*e G5747B|li~ k0u,k*4{.1 zwn+2oW?G, le3qh<H.BG
I+u#~-@;O( JR!~kJxZk) s6`{oXlRA) D!>Fou,n>e FV[c(GeVS8 hjwVvn{?B? k%;5*.vd@v h$zOXe)4G5
eQzd)Y)6b5 w%VS9je?2, F,4^<&,`}K b$U?=$hW8r B!FbmQi}lX B+}l3i7XTN O;qngs80HK KA[*fw7S&+
A31-bQvjry H~MO[h;[(= i0R1)XZo]# L,Gej+!0l] mo|Yl?<;|k APFsC/90Tu Oeg0}n~jbH tfD5VxV3^<
N:f+!Hb5<c c~_GDeTM&8 lP9g@6BjyU Qwb[Gf7PB9 E4,7Q+X]Yf J@q&Mcw5w, b;#d$$!j5c M*6kFvqyDB
zX%h.{~ID7 O%XorGmOw- PB=5,WhSss eQ:(2fCA0R jEY*rxjmuC rEzhc-|/P+ cX:Z96%$uF LH<%-CE{J~
vW>(S7gZ.! pO!WA_B[*$ hSY0l;AV(q HDlt&qRh>* skPoz#v*Zi Mb)VTvJ.hc K:&i]0v:O_ MyW$`9/5a(
oJaZQA3~<9 DR2V$m@&yh fBFMY=d|>m J)Nh$?ghe] OWzJ(yRo8m Qkunb7S/.4 v&m]&0yOKg vHj?F5|NP(
A%}&k3EbEw mYCTicO[%T Af>K&cPQ%M Oi$Q--T;aN p55I8p53/C J3iK_0oCJc JttYGD.Fy$ t[>vs)5sgW
q~1]H,#1B^ b;g/z!4=Dq tb0M|*IPMo rp$S-PTXyt su(hsYiq$5 Q*TrQxE%qx xqO5tLF^Ry tV0y_D6?rn
pyi~Xa,.>. rfCS*l:iGQ ge-:0l+i-% DPPvO:O)v) p.|2:xkR:J Kjf-eFj!hE k(l_~MGgfE s8fFQ9p0v$
is7E3Ipo8h EO>Y3yzlih owcOb~@Sx/ keGcF1ilH+ z2SNF/C]<x np)Z{/!)}) Q+!-Ww^-ix jDS)bmr9Vb
M0fIV~E$_L eML84`,S,g n6Bx(YqojM lt,9tRH:uG iEX&X->T2K h}GZqU]KWi E}l{|Obx=, rXg{@Xrf48
Nwt^v(X4Gm h)4oW@-~?/ I5{yE_nz`| e.hesrjrzX HAB~di%ZSk GXuy,)rB9- B,v_9M+I4> GjSEIT@gT3
rS~o~Fns`C zf!JCT;TGG wN|NcM}*?1 Bz]ZjMh);} D>`|zB0J0s e%WO?V%G-s Auz3-*VYLo z[vH|KZy+?
r<CCk<_mOr rMI:7D0]kM t7U,aSA|39 ydY.EI3ebo CV4rU/,6Sf PJFd^zq&mJ BZILEoG+y6 fkd$(~$V![
tazv,[l{E& e?m:h|6/dC rvX9Fry-#h FP9_7EQfxw o_X:qi&G7t LwwecWu&$w vqZRNgGs|l qERzjuYRU^
Mkm/pKzldQ rQ#:?i-gH! FXJ=$UWj!X F>}t@I,gRJ bO?s/?Cv_8 Cq`2$)/EF? nD(!pQ4x_5 PjNV2J&@[*
B_usp(*]9e H:9fmnAmb- QG>9j.R;7! N{L-R$1]Tm x1#GC&Leqk g?l.uC,}Oz mSr/?IOtsw w+qn$x>vw[
queVA3y-O} FwsT*jAN?| o}stn@`[u$ i130,qWQu_ LvA]q75u8( Re[ee=E.g? H:TRz~r>!c MA-sSAafK>
o4u+z`m:tP FLX5*uWirm Ct(F.kQ*`J O!1g.?N@_2 hV@!h05AGt bU?|%t:O3) oSv)0:k!Ta dnd(XA@e))
i2{>prdhN[ z-Uon6l)CY DAW-I<=*7r yXt&Lc~`9u q02i<jI>f8 wy=ci!DPwQ nhuI&9Rw~d vCAr~MVw7j
N.SI$0tr=! KL~rYj$?f* lQKKn(FQBf q8t~Q{-SFU DVgO&f0H?I Bt>5l:+[T{ G2|q,Xuoj{ Jfe$kiYaO*
QxUs1LuZet t*G28.v0># A63MX|8Y+w d6g%UMEvac C3.63PfCP@ NWh4JWd1}9 s:exiyEGvq G8bcpR#E48
GYhzL3Uvu% mt:)>:4~.T F]/(=&o^a= F`B9GG(dmr b|hF,ResEz I`l+Ik0ho2 rY$V5)dli. rwS!iC~<?w
f{m4PM5u^! NMq%5fJT`4 zR2Q3baXBF e1vM9J^1e7 zlojH2aq/$ vG=U2n/8t< D}6tC`I)X4 Bfm%ImF-5Y
rz<m`=:pg7 Dq-2^<a<#C Hhcjl],GE= dW817+yw;t qp?>{rZAwu Qeh(a7NVzY x.k#_~{$a. yR%5*7lyLB
G;KYnT6(XL jaJSA5/^MJ OK+~E*5gA] s_4h`Xl2zJ b)bxD6xbg^ h87>>d~3>r cyo6]RG4Q} wat^,pLCe)
hG,#-X@12e z0rFxO=iXk m..8s~s=B{ fGb=K]K>j* MLaZJC/k}L qcw?$L=*r* r!i*Ve4v6+ zV-g`6X~C8
OT_RhET=Kq h+RyL0!#*D m/>3uKMs[f jo]tSQS9JH pSJl:4FF]e qh9:D7iI/k w@l69@9|8= GOw^+W<!4!
mACJGoN3FG k=nwwK60y@ rIopPYaxM< I3WX64R694 vYO5N[lHb[ eg{pfj>pAx z[|p2hc8.T G.^=PgN3{6
KbkPJ@.m|S uXmEzx%e=/ b0{((YxLZ} Pjn%ghUO5N vO!g]-~kDp jXC_Wb+OV+ J-<`iQ!A0h HEL&gOERFG
w}}girP4pn A?NDasStfe HJjm^18a5C Dj&Zb%7YlE On_#t0|lzM PKvkT$H6xu tkMCYAGmGx B?tXAZ~99@
c0t%fpB@?C E>H#N&S,C& bgo:$0t79} GqbE~6Ics- qnteN!}+To Dx6Y)Y^%s q-mUP[n2nM ts(5@s,iel
M,*kp7V]]@ E!y&xBNnTz J|FcIX+d6H t-)GEymap; sJYM%^8o|h 5;WpIZ&-y bL_fcy%C9X LHC*+_#CtB
K@Wjz`$7Tu MbIlLT53sg n0Z7zfOXA& BO}YoC;;Vq mE0_cm^gX% zPKw!8X(9n jspehin2D- CJ}_MsY,,}
oqC&!!b^U% M-9~aW0/Y. g8j%cJ)Ing Lj!wb~?{Z} PKyvXt9bns pw8EULcPF* BqVKnpa]4% k[Ml:/hQL<
wdA9>*_}b* C]FXhdk8_u LQS$v7xAPw Mi.LC9;h._ OS%f9P>5+b iHjmIh-F-$ yW}A?ut[Xn JX4.;,Bd*P
z`I!.tQ_p} m^ZHB[e<bP y0STSJY(-h kFo(a1^?n= V)clx.k*v wi2E)kVr*I s3$;XHM<|f n<PnM8e>JT
N/(V}E,U+! svq/#nf=VJ MKCQcr_ty0
""".split()

col = mw.col
did = col.decks.id_for_name(DECK)
if not did:
    raise SystemExit(f"Deck {DECK!r} not found; nothing changed.")
# Search by deck name, then check every card in Python too: in Anki 26.8 a
# "did:<id> is:new" search ignores the is:new part and returns studied cards.
cards = [col.get_card(cid) for cid in col.find_cards(f'"deck:{DECK}"')]
cards = [c for c in cards if c.did == did]
in_deck = {c.note().guid for c in cards}
absent = [g for g in ORDER if g not in in_deck]
if absent:
    raise SystemExit(
        f"{len(absent)} planned cards are not in the deck yet. "
        "Import kids_math_updated.apkg first; nothing changed."
    )
pos = {g: i for i, g in enumerate(ORDER)}
new_cards = [c for c in cards if c.type == 0 and c.reps == 0]  # never shown to the kid
listed = sorted((c for c in new_cards if c.note().guid in pos), key=lambda c: pos[c.note().guid])
others = [c for c in new_cards if c.note().guid not in pos]
for i, c in enumerate(listed + others):  # unplanned new cards go after, never before
    c.due = i
col.update_cards(listed + others)
print(f"Done: {len(listed)} new cards put in order, {len(others)} other new cards placed after them.")
print("Click Decks to refresh.")
