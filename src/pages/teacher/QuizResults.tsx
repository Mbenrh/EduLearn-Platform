import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { quizzesApi } from '../../api/quizzesApi';
import { Badge } from '../../components/ui/Badge';
import type { Quiz } from '../../types';
import { useToast } from '../../components/ui/Toast';
import { apiErrorMessage } from '../../api/client';

interface QuizResultsProps { quiz: Quiz; }

export function QuizResults({ quiz }: QuizResultsProps) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [scores, setScores] = useState<Record<number, string>>({});
  const [selectedAttemptId, setSelectedAttemptId] = useState<number | null>(null);
  const [reviewOutcome, setReviewOutcome] = useState('');
  const [reviewNote, setReviewNote] = useState('');
  const reportQuery = useQuery({
    queryKey: ['proctoring-report', selectedAttemptId],
    queryFn: () => quizzesApi.getProctoringReport(selectedAttemptId!),
    enabled: selectedAttemptId !== null,
  });
  const reviewReport = useMutation({
    mutationFn: () =>
      quizzesApi.reviewProctoringReport(
        selectedAttemptId!,
        reviewOutcome,
        reviewNote,
      ),
    onSuccess: async () => {
      toast('success', 'Revue humaine enregistrée.');
      setReviewOutcome('');
      setReviewNote('');
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ['proctoring-report', selectedAttemptId],
        }),
        queryClient.invalidateQueries({ queryKey: ['quiz-attempts', quiz.id] }),
      ]);
    },
    onError: error => toast('error', apiErrorMessage(error)),
  });

  useEffect(() => {
    if (reportQuery.data?.proctoring.reviewStatus === 'reviewed') {
      setReviewOutcome(reportQuery.data.proctoring.reviewOutcome ?? '');
      setReviewNote(reportQuery.data.proctoring.reviewNote ?? '');
    }
  }, [reportQuery.data]);
  const { data: attempts = [], error } = useQuery({ queryKey: ['quiz-attempts', quiz.id], queryFn: () => quizzesApi.getAttempts(quiz.id) });
  const { data: proctoringSummary, error: proctoringSummaryError } = useQuery({
    queryKey: ['quiz-proctoring-summary', quiz.id],
    queryFn: () => quizzesApi.getProctoringSummary(quiz.id),
    enabled: quiz.proctoringEnabled,
  });
  const { data: pendingAnswers = [], error: pendingError } = useQuery({
    queryKey: ['pending-quiz-answers', quiz.id],
    queryFn: () => quizzesApi.getPendingAnswers(quiz.id),
  });
  const override = useMutation({
    mutationFn: ({ attemptId, answerId, score }: { attemptId: number; answerId: number; score: number }) =>
      quizzesApi.overrideAnswer(attemptId, answerId, score),
    onSuccess: async () => {
      toast('success', 'Note enregistrée et résultat recalculé.');
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['pending-quiz-answers', quiz.id] }),
        queryClient.invalidateQueries({ queryKey: ['quiz-attempts', quiz.id] }),
      ]);
    },
    onError: error => toast('error', apiErrorMessage(error)),
  });

  const buckets = [
    { range: '0–20%', count: attempts.filter(a => a.score <= 20).length },
    { range: '21–40%', count: attempts.filter(a => a.score > 20 && a.score <= 40).length },
    { range: '41–60%', count: attempts.filter(a => a.score > 40 && a.score <= 60).length },
    { range: '61–80%', count: attempts.filter(a => a.score > 60 && a.score <= 80).length },
    { range: '81–100%', count: attempts.filter(a => a.score > 80).length },
  ];

  const avgScore = attempts.length ? Math.round(attempts.reduce((a, b) => a + b.score, 0) / attempts.length) : 0;
  const passRate = attempts.length ? Math.round((attempts.filter(a => a.passed).length / attempts.length) * 100) : 0;

  const exportCSV = () => {
    void quizzesApi.downloadResults(quiz.id, quiz.title)
      .catch(downloadError => toast('error', apiErrorMessage(downloadError)));
  };

  return (
    <div className="p-5 space-y-5">
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-slate-50 dark:bg-slate-800 rounded-xl p-4 text-center">
          <p className="text-2xl font-bold text-slate-900 dark:text-white">{attempts.length}</p>
          <p className="text-[10px] text-slate-500 mt-0.5">Tentatives</p>
        </div>
        <div className="bg-slate-50 dark:bg-slate-800 rounded-xl p-4 text-center">
          <p className="text-2xl font-bold text-slate-900 dark:text-white">{avgScore}%</p>
          <p className="text-[10px] text-slate-500 mt-0.5">Score moyen</p>
        </div>
        <div className="bg-slate-50 dark:bg-slate-800 rounded-xl p-4 text-center">
          <p className="text-2xl font-bold text-emerald-600">{passRate}%</p>
          <p className="text-[10px] text-slate-500 mt-0.5">Taux de réussite</p>
        </div>
      </div>

      {selectedAttemptId !== null && (
        <section className="space-y-4 rounded-2xl border border-indigo-200 bg-indigo-50/40 p-4 dark:border-indigo-900 dark:bg-indigo-950/20">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-xs font-semibold text-slate-900 dark:text-white">
                Rapport de surveillance
              </h3>
              <p className="mt-1 text-[10px] text-slate-500">
                Éléments observés par l’IA — cette indication ne prouve pas une fraude.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedAttemptId(null)}
              className="text-[10px] font-semibold text-slate-500 hover:text-slate-800"
            >
              Fermer
            </button>
          </div>

          {reportQuery.isLoading ? (
            <p className="text-xs text-slate-500">Chargement du rapport…</p>
          ) : reportQuery.error ? (
            <p role="alert" className="text-xs text-red-600">
              {apiErrorMessage(reportQuery.error)}
            </p>
          ) : reportQuery.data ? (
            <div className="space-y-4">
              <p className="rounded-lg bg-amber-50 p-3 text-[10px] text-amber-800 dark:bg-amber-950/40 dark:text-amber-300">
                {reportQuery.data.disclaimer}
              </p>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg bg-white p-3 dark:bg-slate-900">
                  <p className="text-[10px] font-semibold text-slate-500">Étudiant</p>
                  <p className="mt-1 text-xs text-slate-900 dark:text-white">
                    {reportQuery.data.attempt.studentName}
                  </p>
                </div>
                <div className="rounded-lg bg-white p-3 dark:bg-slate-900">
                  <p className="text-[10px] font-semibold text-slate-500">Session</p>
                  <p className="mt-1 break-all text-xs text-slate-900 dark:text-white">
                    {reportQuery.data.proctoring.sessionId || 'Non créée'}
                  </p>
                  <p className="mt-1 text-[10px] text-slate-500">
                    Statut : {reportQuery.data.proctoring.status || 'désactivé'}
                  </p>
                </div>
              </div>

              <div className="rounded-lg bg-white p-3 dark:bg-slate-900">
                <p className="text-[10px] font-semibold text-slate-500">Événements observés</p>
                {!reportQuery.data.observed.serviceAvailable ? (
                  <p className="mt-2 text-xs text-amber-700 dark:text-amber-300">
                    Rapport indisponible : {reportQuery.data.observed.serviceError || 'service inaccessible'}
                  </p>
                ) : reportQuery.data.observed.events.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">Aucun événement enregistré.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {reportQuery.data.observed.events.map((event, index) => (
                      <li
                        key={String(event.event_id ?? index)}
                        className="rounded-lg border border-slate-200 p-2 text-xs text-slate-700 dark:border-slate-700 dark:text-slate-300"
                      >
                        {String(event.event_type ?? 'Événement')}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="space-y-2 rounded-lg bg-white p-3 dark:bg-slate-900">
                <label className="block text-[10px] font-semibold text-slate-600 dark:text-slate-300">
                  Décision humaine
                  <input
                    value={reviewOutcome}
                    onChange={event => setReviewOutcome(event.target.value)}
                    placeholder="Ex. Aucun comportement probant"
                    className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                </label>
                <label className="block text-[10px] font-semibold text-slate-600 dark:text-slate-300">
                  Note de revue
                  <textarea
                    value={reviewNote}
                    onChange={event => setReviewNote(event.target.value)}
                    rows={3}
                    className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                </label>
                {reportQuery.data.proctoring.reviewStatus === 'reviewed' && (
                  <p className="text-[10px] text-emerald-700 dark:text-emerald-300">
                    Revue déjà enregistrée : {reportQuery.data.proctoring.reviewOutcome}
                  </p>
                )}
                <button
                  type="button"
                  disabled={reviewReport.isPending || !reviewOutcome.trim()}
                  onClick={() => reviewReport.mutate()}
                  className="rounded-lg bg-indigo-600 px-3 py-2 text-[10px] font-semibold text-white disabled:opacity-50"
                >
                  Enregistrer la revue humaine
                </button>
              </div>
            </div>
          ) : null}
        </section>
      )}

      <div>
        <h3 className="text-xs font-semibold text-slate-700 dark:text-slate-300 mb-3">Distribution des scores</h3>
        <ResponsiveContainer width="100%" height={160}>
          <BarChart data={buckets}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
            <XAxis dataKey="range" tick={{ fontSize: 10 }} stroke="#94A3B8" />
            <YAxis tick={{ fontSize: 10 }} stroke="#94A3B8" allowDecimals={false} />
            <Tooltip contentStyle={{ borderRadius: '12px', fontSize: '11px' }} />
            <Bar dataKey="count" fill="#4F46E5" radius={[4, 4, 0, 0]} name="Étudiants" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {quiz.proctoringEnabled && (
        <div>
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h3 className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                Synthèse des déviations par étudiant
              </h3>
              <p className="mt-1 text-[10px] text-slate-500">
                Indicateurs d’attention observés — aucune ligne ne constitue une preuve de fraude.
              </p>
            </div>
            {proctoringSummary && (
              <span className="rounded-lg bg-indigo-50 px-2.5 py-1.5 text-[10px] font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                {proctoringSummary.proctoredAttempts} tentative(s) surveillée(s)
              </span>
            )}
          </div>

          {proctoringSummaryError ? (
            <p role="alert" className="text-xs text-red-600">
              Impossible de charger la synthèse de surveillance.
            </p>
          ) : !proctoringSummary ? (
            <p className="text-xs text-slate-500">Chargement de la synthèse…</p>
          ) : proctoringSummary.rows.length === 0 ? (
            <p className="rounded-xl bg-slate-50 p-4 text-center text-xs text-slate-500 dark:bg-slate-800">
              Aucune tentative terminée.
            </p>
          ) : (
            <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
              <table className="w-full min-w-[940px] text-left">
                <thead className="bg-slate-50 text-[10px] uppercase tracking-wide text-slate-500 dark:bg-slate-800/70">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Étudiant</th>
                    <th className="px-3 py-3 font-semibold">Résultat</th>
                    <th className="px-3 py-3 font-semibold">Images analysées</th>
                    <th className="px-3 py-3 font-semibold">Visage absent</th>
                    <th className="px-3 py-3 font-semibold">Visages multiples</th>
                    <th className="px-3 py-3 font-semibold">Changements d’attention</th>
                    <th className="px-3 py-3 font-semibold">Durée max.</th>
                    <th className="px-3 py-3 font-semibold">Total déviations</th>
                    <th className="px-3 py-3 font-semibold">Revue humaine</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {proctoringSummary.rows.map((row) => {
                    const directionLabel = row.attentionDirections
                      .map((item) => `${item.direction}: ${item.count}`)
                      .join(", ")

                    return (
                      <tr
                        key={row.attemptId}
                        className="bg-white text-xs text-slate-700 dark:bg-slate-900 dark:text-slate-300"
                      >
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => setSelectedAttemptId(row.attemptId)}
                            className="font-semibold text-indigo-700 hover:underline dark:text-indigo-300"
                          >
                            {row.studentName}
                          </button>
                          <p className="mt-1 text-[10px] text-slate-500">
                            {row.timeTaken} min · {row.completedAt
                              ? new Date(row.completedAt).toLocaleString("fr-FR")
                              : "Tentative en cours"}
                          </p>
                        </td>
                        <td className="px-3 py-3">
                          <span className="font-bold text-slate-900 dark:text-white">
                            {row.score}%
                          </span>
                          <span className="ml-2 text-[10px]">
                            {row.passed ? "Réussi" : "Échoué"}
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          {row.serviceAvailable
                            ? row.analysisFrameCount
                            : "Indisponible"}
                        </td>
                        <td className="px-3 py-3">{row.faceAbsenceCount}</td>
                        <td className="px-3 py-3">{row.multipleFacesCount}</td>
                        <td className="px-3 py-3">
                          <span className="font-semibold">
                            {row.attentionShiftCount}
                          </span>
                          {directionLabel && (
                            <p className="mt-1 text-[10px] text-slate-500">
                              {directionLabel}
                            </p>
                          )}
                        </td>
                        <td className="px-3 py-3">
                          {row.attentionMaxDurationSeconds
                            ? `${row.attentionMaxDurationSeconds.toFixed(1)} s`
                            : "—"}
                        </td>
                        <td className="px-3 py-3">
                          <span
                            className={`inline-flex min-w-7 justify-center rounded-full px-2 py-1 text-[10px] font-bold ${
                              row.totalDeviationEvents > 0
                                ? "bg-amber-50 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                                : "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300"
                            }`}
                          >
                            {row.totalDeviationEvents}
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          {row.reviewStatus === "reviewed"
                            ? "Revue enregistrée"
                            : row.reviewStatus === "pending"
                              ? "À revoir"
                              : "Non requise"}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <div>
        <h3 className="mb-3 text-xs font-semibold text-slate-700 dark:text-slate-300">Réponses à relire</h3>
        {pendingError ? (
          <p role="alert" className="text-xs text-red-600">{apiErrorMessage(pendingError)}</p>
        ) : pendingAnswers.length === 0 ? (
          <p className="rounded-xl bg-slate-50 p-4 text-center text-xs text-slate-500 dark:bg-slate-800">Aucune réponse en attente de relecture.</p>
        ) : (
          <div className="space-y-3">
            {pendingAnswers.map(item => (
              <article key={item.answerId} className="space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-3 dark:border-amber-900 dark:bg-amber-950/30">
                <p className="text-xs font-semibold text-slate-900 dark:text-white">{item.studentName} · {item.question.text}</p>
                <p className="text-xs text-slate-700 dark:text-slate-300">Réponse : {item.answer.textAnswer || 'Sans réponse'}</p>
                {item.answer.aiFeedback && <p className="text-xs text-slate-600 dark:text-slate-400">Retour IA : {item.answer.aiFeedback}</p>}
                {item.question.rubric && <p className="text-[10px] text-slate-500">Barème : {item.question.rubric}</p>}
                <div className="flex flex-wrap items-center gap-2">
                  <label className="text-[10px] text-slate-600 dark:text-slate-400">
                    Note / {item.question.points}
                    <input
                      type="number"
                      min="0"
                      max={item.question.points}
                      step="0.25"
                      value={scores[item.answerId] ?? String(item.answer.aiScore ?? 0)}
                      onChange={event => setScores(current => ({ ...current, [item.answerId]: event.target.value }))}
                      className="ml-2 w-20 rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                    />
                  </label>
                  <button
                    type="button"
                    disabled={override.isPending}
                    onClick={() => override.mutate({
                      attemptId: item.attemptId,
                      answerId: item.answerId,
                      score: Number(scores[item.answerId] ?? item.answer.aiScore ?? 0),
                    })}
                    className="rounded-lg bg-indigo-600 px-3 py-1.5 text-[10px] font-semibold text-white disabled:opacity-50"
                  >
                    Valider la note
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      <div>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-xs font-semibold text-slate-700 dark:text-slate-300">Résultats détaillés</h3>
          {attempts.length > 0 && <button onClick={exportCSV} className="text-xs text-indigo-600 font-medium hover:underline">Exporter CSV</button>}
        </div>
        {error ? (
          <p role="alert" className="text-xs text-red-600 text-center py-6">Impossible de charger les résultats.</p>
        ) : attempts.length === 0 ? (
          <p className="text-xs text-slate-400 text-center py-6">Aucune tentative pour ce quiz</p>
        ) : (
          <div className="space-y-2">
            {attempts.map(a => (
              <div key={a.id} className="flex items-center gap-3 bg-slate-50 dark:bg-slate-800 rounded-xl px-4 py-3">
                <div className="flex-1">
                  <p className="text-xs font-medium text-slate-900 dark:text-white">{a.studentName}</p>
                  <p className="text-[10px] text-slate-500">{new Date(a.completedAt).toLocaleDateString('fr-FR')} · {a.timeTaken} min</p>
                </div>
                {a.proctoringSessionId && (
                  <button
                    type="button"
                    onClick={() => setSelectedAttemptId(a.id)}
                    className="rounded-lg border border-indigo-200 px-2.5 py-1.5 text-[10px] font-semibold text-indigo-700 hover:bg-indigo-50 dark:border-indigo-900 dark:text-indigo-300 dark:hover:bg-indigo-950"
                  >
                    Rapport IA
                  </button>
                )}
                <span className="text-sm font-bold text-slate-900 dark:text-white">{a.score}%</span>
                <Badge variant={a.passed ? 'emerald' : 'red'}>{a.passed ? 'Réussi' : 'Échoué'}</Badge>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
