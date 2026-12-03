import { formatDate, formatPrice } from '../../utils/market';



const numOrDash = (v) => (v == null || !Number.isFinite(Number(v)) ? 'ÔÇö' : Number(v).toLocaleString('pl-PL', { maximumFractionDigits: 6 }));



const CRITERIA_MAX = {

  context_1d: 15,

  structure_4h: 25,

  sr_position: 20,

  trigger: 30,

  rr: 10,

};



const CRITERIA_LABELS = {

  context_1d: 'Kontekst 1D',

  structure_4h: 'Struktura 4H',

  sr_position: 'Po┼éo┼╝enie wzgl─Ödem S/R',

  trigger: 'Wyzwalacz 1H',

  rr: 'Stosunek zysk/ryzyko (R:R)',

};



const dirLabel = (d) => (d === 'LONG' ? 'ÔćĹ LONG' : d === 'SHORT' ? 'Ôćô SHORT' : 'ÔÇö BRAK KIERUNKU');

const dirClass = (d) => (d === 'LONG' ? 'text-green-400' : d === 'SHORT' ? 'text-red-400' : 'text-[var(--text-muted)]');



const findCriterion = (criteria, id) => criteria.find((c) => c.id === id);



export default function SignalJustification({ instrument, symbol }) {

  const sym = symbol || instrument?.symbol;

  const er = instrument?.entry_readiness || {};

  const tfAlignment = instrument?.timeframe_alignment || {};

  const timeframes = instrument?.timeframes || {};

  const tf4h = timeframes['4H'] || {};

  const tf1h = timeframes['1H'] || {};



  const direction = er.direction || instrument?.decision || 'NONE';

  const entry = er.entry ?? instrument?.entry;

  const stop = er.stop ?? instrument?.stop;

  const target = er.target ?? instrument?.target;

  const rr = er.rr ?? instrument?.rr;



  const criteria = Array.isArray(er.criteria) ? er.criteria : [];

  const criteriaLong = Array.isArray(er.criteria_long) ? er.criteria_long : [];

  const criteriaShort = Array.isArray(er.criteria_short) ? er.criteria_short : [];

  // activeCriteria odpowiada wybranemu kierunkowi g┼é├│wnego sygna┼éu.

  // Przy BRAK KIERUNKU nie podstawiamy kryteri├│w LONG jako fallbacku ÔÇö

  // pokazujemy obie strony jako por├│wnanie bez sugerowania wyboru.

  const activeCriteria =

    direction === 'SHORT' && criteriaShort.length > 0

      ? criteriaShort

      : direction === 'LONG' && criteriaLong.length > 0

        ? criteriaLong

        : criteria;

  const criteriaForDisplay =

    direction === 'NONE' && (criteriaLong.length > 0 || criteriaShort.length > 0)

      ? null

      : activeCriteria;

  const blockers = Array.isArray(er.blockers) ? er.blockers : [];

  const missing = Array.isArray(er.missing) ? er.missing : [];



  const align1d = tfAlignment['1D'] || {};

  const d1Bias = align1d.bias || 'BRAK';

  const d1Status = align1d.status || 'missing';

  const d1Supports =

    direction === 'LONG' && d1Bias === 'LONG'

    || direction === 'SHORT' && d1Bias === 'SHORT';

  const d1Conflicts =

    direction === 'LONG' && d1Bias === 'SHORT'

    || direction === 'SHORT' && d1Bias === 'LONG';



  const structCrit = findCriterion(activeCriteria, 'structure_4h');

  const harmonics = Array.isArray(tf4h.harmonics) ? tf4h.harmonics : [];

  const activeHarmonic = harmonics.find(

    (h) => h.direction === (direction === 'LONG' ? 'bullish' : 'bearish')

      && ['forming', 'active', 'completed'].includes(h.lifecycle || h.status || ''),

  );

  const h4Candles = Array.isArray(tf4h.candles) ? tf4h.candles : [];

  const lastH4Candle = h4Candles.length ? h4Candles[h4Candles.length - 1] : null;



  const triggerCrit = findCriterion(activeCriteria, 'trigger');

  const triggerConfirmed = er.trigger_level != null && triggerCrit ? triggerCrit.points === CRITERIA_MAX.trigger : false;

  const triggerLevel = er.trigger_level;

  const h1Candles = Array.isArray(tf1h.candles) ? tf1h.candles : [];

  const lastH1Candle = h1Candles.length ? h1Candles[h1Candles.length - 1] : null;



  const entryCrit = findCriterion(activeCriteria, 'rr');

  const ctxCrit = findCriterion(activeCriteria, 'context_1d');



  const totalReadiness = er.readiness_pct ?? 0;

  const totalMax = 100;



  return (

    <div className="border border-border rounded-lg bg-panel2 p-4 space-y-4">

      <div className="flex items-center gap-2 mb-2">

        <span className="text-sm font-semibold">­čžş Uzasadnienie sygna┼éu</span>

        <span className={`ml-auto text-xs font-bold ${dirClass(direction)}`}>

          Kierunek: {dirLabel(direction)}

        </span>

      </div>



      <section className="border-t border-border pt-3 space-y-2">

        <div className="flex items-center gap-2 mb-1">

          <span className="text-xs font-bold text-blue-400">1. Kontekst D1</span>

          <span className={`ml-auto text-xs ${d1Supports ? 'text-green-400' : d1Conflicts ? 'text-red-400' : 'text-[var(--text-muted)]'}`}>

            {d1Supports ? 'Wspiera kierunek' : d1Conflicts ? 'Konflikt z kierunkiem' : 'Neutralny / brak danych'}

          </span>

        </div>

        <p className="text-sm text-muted">

          Kierunek 1D: <span className="font-mono">{dirLabel(d1Bias)}</span> ┬Ě status: {d1Status === 'confirms' ? 'zgadza si─Ö z 4H' : d1Status === 'conflict' ? 'sprzeczny z 4H' : d1Status === 'neutral' ? 'neutralny' : 'brak danych'}{' ┬Ě '}

          {ctxCrit ? `ocena: ${ctxCrit.points}/${ctxCrit.max} pkt` : 'brak oceny'}

        </p>

        <p className="text-[0.65rem] text-[var(--text-muted)]">

          {ctxCrit ? ctxCrit.note || `Kontekst 1D: ${d1Bias === 'BRAK' ? 'brak jednoznacznego trendu dziennego' : d1Bias === 'LONG' ? 'trend dzienny wzrostowy' : d1Bias === 'SHORT' ? 'trend dzienny spadkowy' : 'brak danych'}` : 'Brak danych kontekstu 1D.'}

          {d1Conflicts && direction !== 'NONE' && <span className="text-red-400 ml-1 font-bold">UWAGA: neutralny D1 nie jest potwierdzeniem kierunku.</span>}

        </p>

      </section>

      <section className="border-t border-border pt-3 space-y-2">

        <div className="flex items-center gap-2 mb-1">

          <span className="text-xs font-bold text-blue-400">2. Struktura H4 i setup</span>

          <span className={`ml-auto text-xs ${structCrit ? structCrit.points === CRITERIA_MAX.structure_4h ? 'text-green-400' : 'text-amber-400' : 'text-[var(--text-muted)]'}`}>

            {structCrit ? `${structCrit.points}/${structCrit.max} pkt` : 'brak danych'}

          </span>

        </div>

        <p className="text-sm text-muted">

          Kierunek setupu 4H: <span className={`font-mono ${dirClass(direction)}`}>{dirLabel(direction)}</span>{' ┬Ě '}

          Stan struktury: {structCrit ? (structCrit.points === CRITERIA_MAX.structure_4h ? 'zgodna z kierunkiem, formacja aktywna' : 'cz─Ö┼Ťciowa lub brak formacji') : 'brak danych'}

        </p>

        {activeHarmonic && (

          <p className="text-sm text-muted">

            Formacja harmoniczna: <span className="font-mono">{activeHarmonic.name || 'ÔÇö'}</span> ┬Ě kierunek: {dirLabel(activeHarmonic.direction === 'bullish' ? 'LONG' : 'SHORT')}{' ┬Ě '}

            status: {activeHarmonic.status || 'ÔÇö'}{' ┬Ě '}

            czas wykrycia: {activeHarmonic.created_at || activeHarmonic.time_D || 'ÔÇö'}

          </p>

        )}

        {!activeHarmonic && (

          <p className="text-sm text-muted text-[var(--text-muted)]">

            Brak aktualnej formacji harmonicznej wspieraj─ůcej kierunek {dirLabel(direction)}.

          </p>

        )}

        {lastH4Candle && (

          <p className="text-[0.65rem] text-[var(--text-muted)]">

            Ostatnia zamkni─Öta ┼Ťwieca 4H: {formatDate(lastH4Candle.time, true)} ┬Ě close {numOrDash(lastH4Candle.close)}

          </p>

        )}

        {structCrit && structCrit.note && (

          <p className="text-[0.65rem] text-[var(--text-muted)]">{structCrit.note}</p>

        )}

      </section>

      <section className="border-t border-border pt-3 space-y-2">

        <div className="flex items-center gap-2 mb-1">

          <span className="text-xs font-bold text-blue-400">3. Potwierdzenie H1 i trigger</span>

          <span className={`ml-auto text-xs ${triggerConfirmed ? 'text-green-400' : 'text-red-400'}`}>

            {triggerConfirmed ? 'Trigger potwierdzony' : 'Brak potwierdzenia triggera'}

          </span>

        </div>

        <p className="text-sm text-muted">

          Kierunek potwierdzenia 1H: <span className={`font-mono ${dirClass(direction)}`}>{dirLabel(direction)}</span>{' ┬Ě '}

          {triggerConfirmed ? 'Wyzwalacz potwierdzony na zamkni─Ötej ┼Ťwiecy 1H' : 'Wyzwalacz nie zosta┼é potwierdzony ÔÇö brak zamkni─Ötej ┼Ťwiecy spe┼éniaj─ůcej warunki wej┼Ťcia'}

        </p>

        {triggerLevel != null && (

          <p className="text-sm text-muted">Poziom wyzwalacza 1H: <span className="font-mono">{formatPrice(triggerLevel, sym)}</span></p>

        )}

        {lastH1Candle && (

          <p className="text-[0.65rem] text-[var(--text-muted)]">

            Zamkni─Öta ┼Ťwieca triggera 1H: {formatDate(lastH1Candle.time, true)} ┬Ě close {numOrDash(lastH1Candle.close)}

          </p>

        )}

        {triggerCrit && triggerCrit.note && (

          <p className="text-[0.65rem] text-[var(--text-muted)]">{triggerCrit.note}</p>

        )}

        {!triggerConfirmed && (

          <p className="text-[0.65rem] text-red-400">

            UWAGA: brak potwierdzonego wyzwalacza 1H ÔÇö setup nie mo┼╝e przej┼Ť─ç do statusu gotowego do wej┼Ťcia.

          </p>

        )}

      </section>



      <div className="mb-3">

        <div className="flex items-center gap-2 mb-1">

          <span className="text-xs font-bold text-blue-400">4. Entry / SL / TP / RR ÔÇö pochodzenie</span>

        </div>

        <div className="grid gap-2 md:grid-cols-4 text-sm">

          <div className="px-2 py-2 rounded border border-border bg-panel2">

            <div className="text-[0.65rem] text-[var(--text-muted)]">ENTRY</div>

            <div className="font-bold">{entry != null ? formatPrice(entry, sym) : 'Brak danych'}</div>

            <div className="text-[0.6rem] text-[var(--text-muted)] mt-1">z triggera 1H</div>

          </div>

          <div className="px-2 py-2 rounded border border-border bg-panel2">

            <div className="text-[0.65rem] text-[var(--text-muted)]">STOP LOSS</div>

            <div className="font-bold">{stop != null ? formatPrice(stop, sym) : 'Brak danych'}</div>

            <div className="text-[0.6rem] text-[var(--text-muted)] mt-1">ze strefy S/R 1D + bufor 0.25 ATR</div>

          </div>

          <div className="px-2 py-2 rounded border border-border bg-panel2">

            <div className="text-[0.65rem] text-[var(--text-muted)]">TAKE PROFIT</div>

            <div className="font-bold">{target != null ? formatPrice(target, sym) : 'Brak danych'}</div>

            <div className="text-[0.6rem] text-[var(--text-muted)] mt-1">ze ┼Ťrodka strefy S/R 1D</div>

          </div>

          <div className="px-2 py-2 rounded border border-border bg-panel2">

            <div className="text-[0.65rem] text-[var(--text-muted)]">R:R</div>

            <div className="font-bold">{rr != null ? `1:${Number(rr).toFixed(2)}` : 'Brak danych'}</div>

            <div className="text-[0.6rem] text-[var(--text-muted)] mt-1">min. 1.5 (walidacja C1)</div>

          </div>

        </div>

        <p className="text-[0.65rem] text-[var(--text-muted)]">

          Entry: {entry != null ? formatPrice(entry, sym) : 'brak danych'} ÔÇö wyprowadzone z poziomu wyzwalacza 1H ({triggerLevel != null ? formatPrice(triggerLevel, sym) : 'brak triggera'}).{' ┬Ě '}

          SL: {stop != null ? formatPrice(stop, sym) : 'brak danych'} ÔÇö poziom uniewa┼╝nienia ze strefy S/R 1D z buforem 0.25 ATR.{' ┬Ě '}

          TP: {target != null ? formatPrice(target, sym) : 'brak danych'} ÔÇö ┼Ťrodek najbli┼╝szej przeciwnej strefy S/R 1D.{' ┬Ě '}

          RR: {rr != null ? `1:${Number(rr).toFixed(2)}` : 'brak danych'} ÔÇö zgodne z walidacj─ů readiness C1.

          {entryCrit && entryCrit.note && <span className="block mt-1">{entryCrit.note}</span>}

        </p>

      </div>

      <section className="border-t border-border pt-3 space-y-2">

        <div className="flex items-center gap-2 mb-1">

          <span className="text-xs font-bold text-blue-400">5. Gotowo┼Ť─ç setupu i blokady</span>

          <span className={`ml-auto text-xs font-bold ${totalReadiness >= 80 ? 'text-green-400' : totalReadiness >= 30 ? 'text-amber-400' : 'text-red-400'}`}>

            {totalReadiness}%

          </span>

        </div>

        <p className="text-[0.65rem] text-[var(--text-muted)]">

          Gotowo┼Ť─ç oznacza stopie┼ä spe┼énienia warunk├│w setupu, nie szans─Ö na zysk ani prawdopodobie┼ästwo sukcesu.

        </p>



        {direction !== 'NONE' && (

          <div className="space-y-1 mt-2">

            {['context_1d', 'structure_4h', 'sr_position', 'trigger', 'rr'].map((id) => {

              const c = findCriterion(activeCriteria, id);

              const max = CRITERIA_MAX[id];

              const pts = c ? c.points : 0;

              const note = c ? c.note : 'Brak danych';

              const met = pts === max;

              return (

                <div key={id} className="text-sm border-b border-border/50 pb-1 last:border-0">

                  <div className="flex justify-between mb-0.5">

                    <span className="text-[var(--text-muted)]">{CRITERIA_LABELS[id]}</span>

                    <span className={`font-mono ${met ? 'text-green-400' : 'text-red-400'}`}>{pts}/{max} pkt</span>

                  </div>

                  <p className="text-[0.65rem] text-[var(--text-muted)]">{note}</p>

                </div>

              );

            })}

          </div>

        )}

        {direction === 'NONE' && criteriaLong.length > 0 && criteriaShort.length === 0 && (

          <div className="space-y-1 mt-2">

            {['context_1d', 'structure_4h', 'sr_position', 'trigger', 'rr'].map((id) => {

              const c = findCriterion(criteriaLong, id);

              const max = CRITERIA_MAX[id];

              const pts = c ? c.points : 0;

              const note = c ? c.note : 'Brak danych';

              const met = pts === max;

              return (

                <div key={`long-${id}`} className="text-sm border-b border-border/50 pb-1 last:border-0">

                  <div className="flex justify-between mb-0.5">

                    <span className="text-[var(--text-muted)]">{CRITERIA_LABELS[id]}</span>

                    <span className={`font-mono ${met ? 'text-green-400' : 'text-red-400'}`}>{pts}/{max} pkt</span>

                  </div>

                  <p className="text-[0.65rem] text-[var(--text-muted)]">{note}</p>

                </div>

              );

            })}

            <p className="text-[0.65rem] text-[var(--text-muted)] mt-1">

              Uwaga: dost─Öpne s─ů tylko kryteria LONG ÔÇö nie s─ů one potwierdzeniem kierunku przy BRAK KIERUNKU.

            </p>

          </div>

        )}

        {direction === 'NONE' && criteriaShort.length > 0 && criteriaLong.length === 0 && (

          <div className="space-y-1 mt-2">

            {['context_1d', 'structure_4h', 'sr_position', 'trigger', 'rr'].map((id) => {

              const c = findCriterion(criteriaShort, id);

              const max = CRITERIA_MAX[id];

              const pts = c ? c.points : 0;

              const note = c ? c.note : 'Brak danych';

              const met = pts === max;

              return (

                <div key={`short-${id}`} className="text-sm border-b border-border/50 pb-1 last:border-0">

                  <div className="flex justify-between mb-0.5">

                    <span className="text-[var(--text-muted)]">{CRITERIA_LABELS[id]}</span>

                    <span className={`font-mono ${met ? 'text-green-400' : 'text-red-400'}`}>{pts}/{max} pkt</span>

                  </div>

                  <p className="text-[0.65rem] text-[var(--text-muted)]">{note}</p>

                </div>

              );

            })}

            <p className="text-[0.65rem] text-[var(--text-muted)] mt-1">

              Uwaga: dost─Öpne s─ů tylko kryteria SHORT ÔÇö nie s─ů one potwierdzeniem kierunku przy BRAK KIERUNKU.

            </p>

          </div>

        )}



        <div className="mt-3 pt-3 border-t border-border">

          <div className="flex justify-between text-sm mb-1">

            <span className="font-bold">┼ü─ůczna gotowo┼Ť─ç:</span>

            <span className={`font-mono font-bold ${totalReadiness >= 80 ? 'text-green-400' : totalReadiness >= 30 ? 'text-amber-400' : 'text-red-400'}`}>

              {totalReadiness} / {totalMax}

            </span>

          </div>

          {blockers.length > 0 && (

            <div className="mt-2 space-y-1">

              <p className="text-xs font-bold text-red-400">Blokady wej┼Ťcia:</p>

              <ul className="list-disc list-inside text-xs text-red-300/80 space-y-0.5">

                {[...new Set(blockers)].map((b, i) => <li key={i}>{b}</li>)}

              </ul>

            </div>

          )}

          {missing.length > 0 && (

            <div className="mt-2 space-y-1">

              <p className="text-xs font-bold text-amber-400">Brakuj─ůce warunki:</p>

              <ul className="list-disc list-inside text-xs text-amber-300/80 space-y-0.5">

                {[...new Set(missing)].map((m, i) => <li key={i}>{m}</li>)}

              </ul>

            </div>

          )}

          {blockers.length === 0 && missing.length === 0 && (

            <p className="text-xs text-[var(--text-muted)]">Brak blokad i brakuj─ůcych warunk├│w.</p>

          )}

        </div>



        {direction === 'NONE' && criteriaLong.length > 0 && criteriaShort.length > 0 && (

          <div className="mt-4 pt-3 border-t border-border space-y-3">

            <h3 className="text-xs font-bold text-[var(--text-muted)] uppercase">Por├│wnanie kryteri├│w LONG i SHORT (brak kierunku g┼é├│wnego)</h3>

            <div className="grid gap-2 md:grid-cols-2">

              <div className="space-y-1">

                <div className="flex justify-between text-sm mb-1">

                  <span className="font-bold text-green-400">LONG ÔÇö gotowo┼Ť─ç: {er.scores?.LONG?.readiness_pct ?? 'ÔÇö'}/100</span>

                </div>

                {['context_1d', 'structure_4h', 'sr_position', 'trigger', 'rr'].map((id) => {

                  const c = findCriterion(criteriaLong, id);

                  const max = CRITERIA_MAX[id];

                  const pts = c ? c.points : 0;

                  const note = c ? c.note : 'Brak danych';

                  const met = pts === max;

                  return (

                    <div key={`long-${id}`} className="text-sm border-b border-border/50 pb-1 last:border-0">

                      <div className="flex justify-between mb-0.5">

                        <span className="text-[var(--text-muted)]">{CRITERIA_LABELS[id]}</span>

                        <span className={`font-mono ${met ? 'text-green-400' : 'text-red-400'}`}>{pts}/{max} pkt</span>

                      </div>

                      <p className="text-[0.65rem] text-[var(--text-muted)]">{note}</p>

                    </div>

                  );

                })}

              </div>

              <div className="space-y-1">

                <div className="flex justify-between text-sm mb-1">

                  <span className="font-bold text-red-400">SHORT ÔÇö gotowo┼Ť─ç: {er.scores?.SHORT?.readiness_pct ?? 'ÔÇö'}/100</span>

                </div>

                {['context_1d', 'structure_4h', 'sr_position', 'trigger', 'rr'].map((id) => {

                  const c = findCriterion(criteriaShort, id);

                  const max = CRITERIA_MAX[id];

                  const pts = c ? c.points : 0;

                  const note = c ? c.note : 'Brak danych';

                  const met = pts === max;

                  return (

                    <div key={`short-${id}`} className="text-sm border-b border-border/50 pb-1 last:border-0">

                      <div className="flex justify-between mb-0.5">

                        <span className="text-[var(--text-muted)]">{CRITERIA_LABELS[id]}</span>

                        <span className={`font-mono ${met ? 'text-green-400' : 'text-red-400'}`}>{pts}/{max} pkt</span>

                      </div>

                      <p className="text-[0.65rem] text-[var(--text-muted)]">{note}</p>

                    </div>

                  );

                })}

              </div>

            </div>

            <p className="text-[0.65rem] text-[var(--text-muted)] mt-2">

              Gotowo┼Ť─ç g┼é├│wnego sygna┼éu: <span className="font-mono">{totalReadiness} / {totalMax}</span> ÔÇö odpowiada kierunkowi BRAK KIERUNKU (brak wyboru LONG/SHORT).

            </p>

          </div>

        )}

        {direction === 'NONE' && (criteriaLong.length === 0 || criteriaShort.length === 0) && (

          <p className="text-[0.65rem] text-[var(--text-muted)] mt-2">

            Gotowo┼Ť─ç g┼é├│wnego sygna┼éu: <span className="font-mono">{totalReadiness} / {totalMax}</span> ÔÇö brak kryteri├│w LONG/SHORT do por├│wnania. Kierunek: BRAK KIERUNKU.

          </p>

        )}



        <p className="text-[0.65rem] text-[var(--text-muted)] mt-2">

          Status setupu: <span className="font-mono">{er.setup_status || 'BRAK SETUPU'}</span> ┬Ě wej┼Ťcie dozwolone: <span className={`font-mono ${er.entry_allowed ? 'text-green-400' : 'text-red-400'}`}>{er.entry_allowed ? 'tak' : 'nie'}</span>

        </p>

      </section>

      <section className="border-t border-border pt-3 space-y-1">

        <p className="text-[0.6rem] text-[var(--text-muted)]">

          Uzasadnienie korzysta z tych samych obiekt├│w wynikowych (entry_readiness, timeframe_alignment, timeframes) co g┼é├│wny sygna┼é 4H.{' '}

          <span className="font-mono">Symbol: {sym} ┬Ě interwa┼é g┼é├│wny: 4H ┬Ě wygenerowano: {er.generated_at || 'ÔÇö'}</span>

        </p>

      </section>

    </div>

  );

}

