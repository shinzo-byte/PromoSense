import axios from 'axios';

export const api = axios.create({baseURL: import.meta.env.VITE_API_URL || '/api', timeout: 90000});
export const staticMode = import.meta.env.VITE_STATIC_REPORTS === '1';
export const loadReport = (path, options) => staticMode
  ? axios.get(import.meta.env.BASE_URL + 'snapshot/' + path.split('/').pop().split('?')[0] + '.json', options)
  : api.get(path,options);
export const errorMessage = error => {
  const detail = error.response?.data?.detail;
  return typeof detail === 'string' ? detail : 'The service could not complete this request.';
};
