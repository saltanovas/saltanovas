import { CustomError, logger } from "./utils.js";

// Keep the actual token names so gaps in numbering do not cause empty requests.
const tokenNames = Object.keys(process.env)
  .filter((name) => /^PAT_[1-9]\d*$/.test(name) && process.env[name])
  .sort((a, b) => Number(a.slice(4)) - Number(b.slice(4)));
const RETRIES = tokenNames.length;

/**
 * @typedef {import("axios").AxiosResponse} AxiosResponse Axios response.
 * @typedef {(variables: object, token: string, attempt: number) => Promise<AxiosResponse>} FetcherFunction Fetcher function.
 */

/**
 * Try to execute the fetcher function until it succeeds or the max number of retries is reached.
 *
 * @param {FetcherFunction} fetcher The fetcher function.
 * @param {object} variables Object with arguments to pass to the fetcher function.
 * @param {number} retries Index of the first token to try.
 * @returns {Promise<AxiosResponse>} The response from the fetcher function.
 */
const retryer = async (fetcher, variables, retries = 0) => {
  if (!RETRIES) {
    throw new CustomError("No GitHub API tokens found", CustomError.NO_TOKENS);
  }
  for (let attempt = retries; attempt < RETRIES; attempt++) {
    const name = tokenNames[attempt];
    try {
      const response = await fetcher(variables, process.env[name], attempt);
      if (response.data.errors?.[0]?.type !== "RATE_LIMITED") {
        return response;
      }
    } catch (error) {
      if (!error.response) {
        throw error;
      }
      const message = error.response.data?.message;
      if (
        message !== "Bad credentials" &&
        message !== "Sorry. Your account was suspended."
      ) {
        return error.response;
      }
    }
    logger.log(`${name} Failed`);
  }
  throw new CustomError(
    "Downtime due to GitHub API rate limiting",
    CustomError.MAX_RETRY,
  );
};

export { retryer, RETRIES };
export default retryer;
